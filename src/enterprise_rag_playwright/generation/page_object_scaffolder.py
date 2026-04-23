from __future__ import annotations

from pathlib import Path

from enterprise_rag_playwright.framework.page_catalog import page_file_for_class, page_object_file_for_class
from enterprise_rag_playwright.framework.patcher import ensure_locator_import, ensure_locator_file, ensure_page_file
from enterprise_rag_playwright.models.domain import FrameworkManifest


def scaffold_page_objects(
    framework_dir: Path,
    manifest: FrameworkManifest,
    page_catalog_decisions: list[dict],
    required_classes: list[str] | None = None,
) -> list[dict]:
    decisions: list[dict] = []
    grouped: dict[str, list[dict]] = {}
    for entry in page_catalog_decisions:
        grouped.setdefault(entry['page_class'], []).append(entry)

    all_classes = set(grouped)
    all_classes.update(required_classes or [])

    for class_name in sorted(all_classes):
        locator_file = page_object_file_for_class(framework_dir, manifest, class_name)
        page_file = page_file_for_class(framework_dir, manifest, class_name)
        ensure_locator_file(locator_file)
        ensure_page_file(page_file, locator_file)
        ensure_locator_import(page_file, locator_file)
        entries = grouped.get(class_name, [])
        decisions.append({
            'page_class': class_name,
            'page_file': str(page_file),
            'locator_file': str(locator_file),
            'locator_count': len(entries),
            'status': 'ensured',
        })
    return decisions
