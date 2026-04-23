from __future__ import annotations

import re
from pathlib import Path
from typing import Iterable

import orjson

from enterprise_rag_playwright.framework.page_catalog import group_snapshots_by_page_class, page_object_file_for_class
from enterprise_rag_playwright.framework.patcher import append_locator, ensure_locator_file
from enterprise_rag_playwright.models.domain import DOMElement, FrameworkManifest, RouteSnapshot


def _clean_text(text: str, limit: int = 80) -> str:
    value = re.sub(r"\s+", " ", text or "").strip()
    return value[:limit]


def _element_base_name(element: DOMElement) -> str:
    for candidate in [element.test_id, element.element_id, element.name, element.label, element.placeholder, element.text]:
        value = _clean_text(candidate)
        if value:
            return value
    return f"{element.tag}_{element.role or 'element'}"


def _to_camel(text: str) -> str:
    tokens = re.findall(r"[A-Za-z0-9]+", text)
    if not tokens:
        return "generatedLocator"
    head, *tail = tokens[:6]
    return head[:1].lower() + head[1:] + ''.join(token[:1].upper() + token[1:] for token in tail)


def _locator_suffix(element: DOMElement) -> str:
    if element.tag == 'button' or element.role == 'button':
        return 'Button'
    if element.tag == 'a' or element.role == 'link':
        return 'Link'
    if element.tag == 'select' or element.role == 'combobox':
        return 'Select'
    if element.input_type == 'checkbox' or element.role == 'checkbox':
        return 'Checkbox'
    if element.tag == 'textarea':
        return 'Textarea'
    if element.tag == 'input':
        return 'Input'
    return 'Locator'


def _best_locator_definition(element: DOMElement) -> tuple[dict | None, str]:
    if element.test_id:
        return ({"kind": "testid", "value": element.test_id, "fallback": f"[data-testid='{element.test_id}'], [data-test='{element.test_id}'], [data-qa='{element.test_id}']"}, 'testid')
    if element.label:
        return ({"kind": "label", "value": element.label, "fallback": element.css_path or ''}, 'label')
    if element.role and (element.text or element.label):
        name = element.text or element.label
        return ({"kind": "role", "role": element.role, "options": {"name": name}, "fallback": element.css_path or ''}, 'role')
    if element.placeholder:
        return ({"kind": "placeholder", "value": element.placeholder, "fallback": element.css_path or ''}, 'placeholder')
    if element.element_id:
        return ({"kind": "selector", "value": f"#{element.element_id}"}, 'id')
    if element.name:
        return ({"kind": "selector", "value": f"[name='{element.name}']"}, 'name')
    if element.css_path:
        return ({"kind": "selector", "value": element.css_path}, 'css')
    return None, 'none'


def _route_weight(snapshot: RouteSnapshot) -> int:
    path_depth = len([part for part in snapshot.url.split('/') if part])
    return path_depth + len(snapshot.elements)


def _dedupe_elements(elements: Iterable[tuple[RouteSnapshot, DOMElement]]) -> list[tuple[RouteSnapshot, DOMElement]]:
    seen: set[tuple[str, str, str, str]] = set()
    result: list[tuple[RouteSnapshot, DOMElement]] = []
    for snapshot, element in sorted(elements, key=lambda item: _route_weight(item[0]), reverse=True):
        definition, _ = _best_locator_definition(element)
        fingerprint = (
            repr(definition),
            _clean_text(element.text),
            _clean_text(element.label),
            _clean_text(element.placeholder),
        )
        if not definition or fingerprint in seen:
            continue
        seen.add(fingerprint)
        result.append((snapshot, element))
    return result


def materialize_page_catalogs(framework_dir: Path, manifest: FrameworkManifest, snapshots: list[RouteSnapshot], report_dir: Path | None = None) -> list[dict]:
    grouped = group_snapshots_by_page_class(snapshots, manifest=manifest)
    decisions: list[dict] = []
    for class_name, page_snapshots in grouped.items():
        locator_file = page_object_file_for_class(framework_dir, manifest, class_name)
        ensure_locator_file(locator_file)
        used_keys: set[str] = set()
        flattened = [(snapshot, element) for snapshot in page_snapshots for element in snapshot.elements if element.visible]
        for snapshot, element in _dedupe_elements(flattened):
            definition, strategy = _best_locator_definition(element)
            if not definition:
                continue
            key = _to_camel(_element_base_name(element)) + _locator_suffix(element)
            original_key = key
            counter = 2
            while key in used_keys:
                key = f"{original_key}{counter}"
                counter += 1
            used_keys.add(key)
            comment = ' | '.join(item for item in [snapshot.title or class_name, snapshot.url, f"strategy={strategy}", _clean_text(element.text or element.label or element.placeholder or element.name)] if item)
            append_locator(locator_file, key, definition, comment=comment)
            decisions.append({
                'page_class': class_name,
                'locator_file': str(locator_file),
                'locator_key': key,
                'locator_definition': definition,
                'strategy': strategy,
                'url': snapshot.url,
                'tag': element.tag,
                'role': element.role,
            })
    if report_dir:
        report_dir.mkdir(parents=True, exist_ok=True)
        (report_dir / 'page_catalog_report.json').write_bytes(orjson.dumps(decisions, option=orjson.OPT_INDENT_2))
    return decisions
