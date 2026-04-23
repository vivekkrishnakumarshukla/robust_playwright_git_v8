from __future__ import annotations

import re
from pathlib import Path

import orjson

from enterprise_rag_playwright.dom.crawler import load_dom_inventory
from enterprise_rag_playwright.dom.resolver import resolve_locator_candidates
from enterprise_rag_playwright.framework.analyzer import analyze_framework, write_manifest
from enterprise_rag_playwright.framework.page_catalog import infer_page_class_name, page_object_file_for_class
from enterprise_rag_playwright.generation.page_catalog_builder import materialize_page_catalogs
from enterprise_rag_playwright.generation.page_object_completer import complete_or_create_method
from enterprise_rag_playwright.generation.page_object_scaffolder import scaffold_page_objects
from enterprise_rag_playwright.models.domain import PageMethod, StepAction
from enterprise_rag_playwright.providers.base import LLMProvider
from enterprise_rag_playwright.validation.self_heal import self_heal_framework


def _humanize(name: str) -> str:
    text = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", name)
    text = re.sub(r"[_\-]+", " ", text)
    return re.sub(r"\s+", " ", text).strip().lower()


def _guess_action(method: PageMethod, hint_text: str) -> str:
    name = method.method_name.lower()
    text = hint_text.lower()
    if name.startswith(("open", "navigate", "goto")) or "pass the url" in text:
        return "navigate"
    if name.startswith(("click", "tap", "press")):
        return "click"
    if name.startswith(("enter", "type", "fill", "set")):
        return "fill"
    if name.startswith(("select", "choose")):
        return "select"
    if name.startswith(("verify", "assert", "expect")):
        return "assert_text"
    if name.startswith("wait"):
        return "wait"
    return "unknown"


def _guess_target(method: PageMethod, class_name: str, hint_text: str) -> str:
    text = hint_text.strip() or _humanize(method.method_name)
    name_text = _humanize(method.method_name)
    for prefix in [
        "click ", "enter ", "type ", "fill ", "select ", "choose ",
        "verify ", "assert ", "open ", "navigate ", "goto ", "wait for ",
    ]:
        if name_text.startswith(prefix):
            name_text = name_text[len(prefix):]
            break
    combined = (text + " " + name_text).strip()
    base = combined or name_text or class_name.replace("Page", "")
    base = re.sub(r"\b(?:async|method|locator|add|write|the|of|to|for|verify|click|enter|fill|select|open|page)\b", " ", base, flags=re.IGNORECASE)
    base = re.sub(r"\s+", " ", base).strip()
    return base or class_name.replace("Page", "")


def _infer_step_from_method(method: PageMethod) -> StepAction:
    comment_text = " ".join(method.comments)
    action = _guess_action(method, comment_text)
    class_hint = method.class_name.replace("Page", "")
    target = _guess_target(method, method.class_name, comment_text)
    expected = target if action == "assert_text" else ""
    raw_text = comment_text.strip() or _humanize(method.method_name)
    return StepAction(index=0, raw_text=raw_text, action=action, target=target, value="", expected=expected, page_hint=class_hint, data_key="")


def _required_classes(manifest, snapshots) -> list[str]:
    classes = {method.class_name for method in manifest.methods}
    classes.update(Path(path).stem for path in manifest.page_files)
    classes.update(Path(path).stem for path in manifest.page_object_files)
    for snap in snapshots:
        classes.add(infer_page_class_name(snap, manifest=manifest))
    return sorted(item for item in classes if item)


def _locator_coverage_audit(framework_dir: Path, manifest, decisions: list[dict]) -> list[dict]:
    locator_by_page: dict[str, int] = {}
    for item in manifest.locators:
        locator_by_page[Path(item.file_path).stem] = locator_by_page.get(Path(item.file_path).stem, 0) + 1
    audit: list[dict] = []
    for class_name in _required_classes(manifest, []):
        locator_file = page_object_file_for_class(framework_dir, manifest, class_name)
        count = locator_by_page.get(class_name, 0)
        audit.append({
            'page_class': class_name,
            'locator_file': str(locator_file),
            'locator_count': count,
            'status': 'ok' if count else 'missing_locators',
            'note': '' if count else 'No locators materialized for this page. Re-run scan-dom with broader crawl or codegen walkthrough.',
        })
    decisions.extend({**item, 'decision_type': 'locator_audit'} for item in audit)
    return audit


def prepare_framework(provider: LLMProvider, framework_dir: Path, workspace_dir: Path, report_dir: Path | None = None) -> tuple[Path, list[dict]]:
    manifest = analyze_framework(framework_dir)
    snapshots = load_dom_inventory(workspace_dir)
    decisions: list[dict] = []

    page_catalog_decisions = materialize_page_catalogs(
        framework_dir=framework_dir,
        manifest=manifest,
        snapshots=snapshots,
        report_dir=report_dir,
    )
    decisions.extend([{**item, 'decision_type': 'catalog_locator'} for item in page_catalog_decisions])

    manifest = analyze_framework(framework_dir)
    scaffold_decisions = scaffold_page_objects(
        framework_dir,
        manifest,
        page_catalog_decisions,
        required_classes=_required_classes(manifest, snapshots),
    )
    decisions.extend([{**item, 'decision_type': 'scaffold_page'} for item in scaffold_decisions])

    manifest = analyze_framework(framework_dir)
    for method in manifest.methods:
        if not method.is_incomplete:
            continue
        step = _infer_step_from_method(method)
        page_file = Path(method.file_path)
        locator_file = page_object_file_for_class(framework_dir, manifest, method.class_name)
        page_specific_snapshots = [
            snap for snap in snapshots if method.class_name.replace('Page', '').lower() in f"{snap.title} {snap.url}".lower()
        ]
        candidates = resolve_locator_candidates(step, page_specific_snapshots or snapshots, top_k=8)
        payload = complete_or_create_method(
            provider=provider,
            step=step,
            class_name=method.class_name,
            page_file=page_file,
            locator_file=locator_file,
            existing_method=method,
            locator_candidates=candidates,
        )
        decisions.append(
            {
                'decision_type': 'complete_incomplete_method',
                'class_name': method.class_name,
                'method_name': method.method_name,
                'status': 'patched',
                'step': step.to_dict(),
                'candidate_count': len(candidates),
                'locator_key': payload.get('locator_key', ''),
                'reason': payload.get('explanation', ''),
            }
        )

    healed = self_heal_framework(provider, framework_dir, output_dir=report_dir)
    decisions.extend([{**item, 'decision_type': 'self_heal'} for item in healed])

    refreshed = analyze_framework(framework_dir)
    audit = _locator_coverage_audit(framework_dir, refreshed, decisions)
    manifest_path = write_manifest(refreshed, workspace_dir)
    if report_dir:
        report_dir.mkdir(parents=True, exist_ok=True)
        (report_dir / 'framework_prepare_report.json').write_bytes(orjson.dumps(decisions, option=orjson.OPT_INDENT_2))
        (report_dir / 'locator_coverage_audit.json').write_bytes(orjson.dumps(audit, option=orjson.OPT_INDENT_2))
    return manifest_path, decisions
