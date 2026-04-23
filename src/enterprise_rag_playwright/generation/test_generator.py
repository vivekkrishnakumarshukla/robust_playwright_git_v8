from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from enterprise_rag_playwright.dom.crawler import load_dom_inventory
from enterprise_rag_playwright.dom.resolver import resolve_locator_candidates
from enterprise_rag_playwright.framework.analyzer import analyze_framework, write_manifest
from enterprise_rag_playwright.framework.page_catalog import infer_page_class_name, page_file_for_class, page_object_file_for_class
from enterprise_rag_playwright.framework.reuse_resolver import resolve_reusable_methods
from enterprise_rag_playwright.generation.action_parser import parse_functional_testcases
from enterprise_rag_playwright.generation.framework_preparer import prepare_framework
from enterprise_rag_playwright.generation.page_object_completer import complete_or_create_method
from enterprise_rag_playwright.indexing.vector_store import LocalVectorStore
from enterprise_rag_playwright.models.domain import GenerationDecision, RouteSnapshot, StepAction
from enterprise_rag_playwright.providers.base import LLMProvider
from enterprise_rag_playwright.utils.files import write_text
from enterprise_rag_playwright.validation.self_heal import self_heal_framework


@dataclass
class StepPlan:
    step: StepAction
    decision_type: str
    class_name: str = ""
    variable_name: str = ""
    method_name: str = ""
    locator_key: str = ""
    explanation: str = ""


def _slugify(value: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9]+", "_", value.strip().lower())
    cleaned = re.sub(r"_+", "_", cleaned).strip("_")
    return cleaned or "generated_test"


def _to_var_name(class_name: str) -> str:
    return class_name[:1].lower() + class_name[1:] if class_name else "pageObject"


def _find_existing_method(manifest, class_name: str, method_name: str):
    for method in manifest.methods:
        if method.class_name == class_name and method.method_name == method_name:
            return method
    return None


def _page_class_for_step(step: StepAction, snapshots: list[RouteSnapshot], manifest) -> str:
    page_hint = (step.page_hint or "").lower()
    target_text = " ".join([step.raw_text, step.target, step.expected, step.value, page_hint]).lower()
    for page_file in manifest.page_files:
        stem = Path(page_file).stem
        base = stem.lower().replace("page", "")
        if stem.lower() in target_text or (base and base in target_text):
            return stem
    if snapshots:
        candidate_snapshots = [
            snap
            for snap in snapshots
            if any(token in f"{snap.title} {snap.url}".lower() for token in [page_hint, step.target.lower(), step.expected.lower()] if token)
        ] or snapshots
        return infer_page_class_name(candidate_snapshots[0], manifest=manifest)
    return "GeneratedPage"


def _method_call(variable_name: str, method_name: str, step: StepAction) -> str:
    if step.action in {"fill", "select"} and step.value:
        return f"await {variable_name}.{method_name}({step.value!r});"
    if step.action == "assert_text" and step.expected:
        return f"await {variable_name}.{method_name}({step.expected!r});"
    if step.action == "navigate":
        return f"await {variable_name}.{method_name}(process.env.BASE_URL || '/');"
    return f"await {variable_name}.{method_name}();"


def _plan_steps(provider: LLMProvider, manifest, vector_store: LocalVectorStore, steps, workspace_dir: Path):
    snapshots = load_dom_inventory(workspace_dir)
    plans: list[StepPlan] = []
    for step in steps:
        retrieval_hits = vector_store.search(provider, step.raw_text, top_k=6) if vector_store.exists() else []
        reusable = resolve_reusable_methods(step, manifest, retrieval_hits, top_k=5)
        selected_complete = next((item for item in reusable if item.score >= 0.32 and not item.is_incomplete), None)
        if selected_complete:
            plans.append(
                StepPlan(
                    step=step,
                    decision_type="reuse",
                    class_name=selected_complete.page_name,
                    variable_name=_to_var_name(selected_complete.page_name),
                    method_name=selected_complete.method_name,
                    explanation=selected_complete.reason,
                )
            )
            continue

        selected_incomplete = reusable[0] if reusable else None
        class_name = selected_incomplete.page_name if selected_incomplete else _page_class_for_step(step, snapshots, manifest)
        page_file = page_file_for_class(Path(manifest.framework_dir), manifest, class_name)
        locator_file = page_object_file_for_class(Path(manifest.framework_dir), manifest, class_name)
        existing_method = _find_existing_method(manifest, selected_incomplete.page_name, selected_incomplete.method_name) if selected_incomplete else None
        scoped_snapshots = [snap for snap in snapshots if class_name.replace("Page", "").lower() in f"{snap.title} {snap.url}".lower()]
        locator_candidates = resolve_locator_candidates(step, scoped_snapshots or snapshots, top_k=8)
        payload = complete_or_create_method(
            provider=provider,
            step=step,
            class_name=class_name,
            page_file=page_file,
            locator_file=locator_file,
            existing_method=existing_method,
            locator_candidates=locator_candidates,
        )
        manifest = analyze_framework(Path(manifest.framework_dir))
        write_manifest(manifest, workspace_dir)
        plans.append(
            StepPlan(
                step=step,
                decision_type="patch_or_create",
                class_name=class_name,
                variable_name=_to_var_name(class_name),
                method_name=payload["method_name"],
                locator_key=payload.get("locator_key", ""),
                explanation=payload.get("explanation", ""),
            )
        )
    return plans


def generate_tests(provider: LLMProvider, framework_dir: Path, testcase_file: Path, workspace_dir: Path, output_dir: Path):
    output_dir.mkdir(parents=True, exist_ok=True)
    prepare_framework(provider, framework_dir, workspace_dir, report_dir=output_dir)
    manifest = analyze_framework(framework_dir)
    write_manifest(manifest, workspace_dir)

    vector_store = LocalVectorStore(workspace_dir / "index")
    testcase_text = testcase_file.read_text(encoding="utf-8")
    steps = parse_functional_testcases(provider, testcase_text)
    plans = _plan_steps(provider, manifest, vector_store, steps, workspace_dir)

    required_classes: list[str] = []
    for plan in plans:
        if plan.class_name and plan.class_name not in required_classes:
            required_classes.append(plan.class_name)

    generated_lines = ["const { test } = require('../../testFixtures/base.fixture');"]
    for class_name in required_classes:
        generated_lines.append(f"const {{ {class_name} }} = require('../../pages/{class_name}');")
    generated_lines.extend(["", f"test('{testcase_file.stem.replace('_', ' ')}', async ({{ app }}) => {{"])
    for class_name in required_classes:
        generated_lines.append(f"  const {_to_var_name(class_name)} = new {class_name}(app.page);")
    generated_lines.append("")

    decisions = []
    for plan in plans:
        step = plan.step
        generated_lines.append(f"  // Step {step.index}: {step.raw_text}")
        code_line = "  " + _method_call(plan.variable_name, plan.method_name, step)
        generated_lines.append(code_line)
        decisions.append(
            GenerationDecision(
                step=step,
                decision_type=plan.decision_type,
                page_name=plan.class_name,
                method_name=plan.method_name,
                locator_key=plan.locator_key,
                code_line=code_line.strip(),
                explanation=plan.explanation,
                is_unmapped=False,
            )
        )
        generated_lines.append("")

    generated_lines.extend(["});", ""])
    spec_path = output_dir / "tests" / f"{_slugify(testcase_file.stem)}.spec.js"
    write_text(spec_path, "\n".join(generated_lines))

    self_heal_framework(provider, framework_dir, output_dir=output_dir)
    self_heal_framework(provider, output_dir, output_dir=output_dir)
    return spec_path, decisions
