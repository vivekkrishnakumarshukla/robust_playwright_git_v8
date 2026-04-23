from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any

from enterprise_rag_playwright.utils.files import read_text, write_text

PATCH_MARKER = "// === AI GENERATED PATCH ==="


def derive_locator_export_name(locator_file: Path) -> str:
    text = read_text(locator_file) if locator_file.exists() else ""
    match = re.search(r"exports\.([A-Za-z_][A-Za-z0-9_]*)\s*=", text)
    if match:
        return match.group(1)
    stem = locator_file.stem
    return stem[:1].lower() + stem[1:] + "Locators"


def ensure_locator_file(locator_file: Path) -> Path:
    if locator_file.exists():
        return locator_file
    export_name = derive_locator_export_name(locator_file)
    write_text(locator_file, f"exports.{export_name} = {{\n}};\n")
    return locator_file


def ensure_page_file(page_file: Path, locator_file: Path) -> Path:
    if page_file.exists():
        return page_file
    class_name = page_file.stem
    locator_export = derive_locator_export_name(locator_file)
    module_path = os.path.relpath(locator_file, start=page_file.parent).replace("\\", "/")
    if not module_path.startswith("."):
        module_path = "./" + module_path
    if module_path.endswith(".js"):
        module_path = module_path[:-3]
    template = f"""const {{ expect }} = require('@playwright/test');
const {{ {locator_export} }} = require('{module_path}');

class {class_name} {{
  constructor(page) {{
    this.page = page;
  }}

  _resolveDefinition(definition) {{
    if (!definition) return this.page.locator('body');
    if (typeof definition === 'string') return this.page.locator(definition);
    if (definition.kind === 'role') return this.page.getByRole(definition.role, definition.options || {{}});
    if (definition.kind === 'label') return this.page.getByLabel(definition.value);
    if (definition.kind === 'placeholder') return this.page.getByPlaceholder(definition.value);
    if (definition.kind === 'text') return this.page.getByText(definition.value, definition.options || {{}});
    if (definition.kind === 'testid') return this.page.locator(definition.fallback || `[data-testid="${{definition.value}}"]`);
    return this.page.locator(definition.fallback || definition.value || 'body');
  }}

  _resolveByKey(key) {{
    return this._resolveDefinition({locator_export}[key]);
  }}
}}

module.exports = {{ {class_name} }};
"""
    write_text(page_file, template)
    return page_file


def _js_literal(value: Any) -> str:
    if isinstance(value, str):
        return repr(value)
    return json.dumps(value, ensure_ascii=False)


def append_locator(locator_file: Path, key: str, value: Any, comment: str = "") -> None:
    ensure_locator_file(locator_file)
    text = read_text(locator_file)
    if re.search(rf"\b{re.escape(key)}\b\s*:", text):
        return
    line = f"  {key}: {_js_literal(value)},"
    block = line if not comment else f"  // {comment}\n{line}"
    close_index = text.rfind('}')
    if close_index == -1:
        write_text(locator_file, text.rstrip() + "\n" + block + "\n")
        return
    prefix = text[:close_index].rstrip()
    suffix = text[close_index:]
    if not prefix.endswith('{') and not prefix.endswith(','):
        prefix += ','
    updated = prefix + '\n' + block + '\n' + suffix.lstrip()
    write_text(locator_file, updated if updated.endswith('\n') else updated + '\n')


def ensure_locator_import(page_file: Path, locator_file: Path) -> str:
    ensure_page_file(page_file, locator_file)
    export_name = derive_locator_export_name(locator_file)
    module_path = os.path.relpath(locator_file, start=page_file.parent).replace("\\", "/")
    if not module_path.startswith("."):
        module_path = "./" + module_path
    if module_path.endswith(".js"):
        module_path = module_path[:-3]
    require_line = f"const {{ {export_name} }} = require('{module_path}');"
    text = read_text(page_file)
    if require_line not in text:
        lines = text.splitlines()
        insert_at = 0
        while insert_at < len(lines) and lines[insert_at].startswith("const "):
            insert_at += 1
        lines.insert(insert_at, require_line)
        write_text(page_file, "\n".join(lines) + "\n")
    return export_name


def ensure_expect_import(page_file: Path) -> None:
    text = read_text(page_file)
    required = "const { expect } = require('@playwright/test');"
    if required in text:
        return
    write_text(page_file, required + "\n" + text)


def append_method(page_file: Path, method_name: str, params: list[str], method_body: str) -> None:
    text = read_text(page_file)
    if re.search(rf"\b{re.escape(method_name)}\s*\(", text):
        return
    insertion = f"\n  {PATCH_MARKER}\n  async {method_name}({', '.join(params)}) {method_body}\n"
    updated = re.sub(r"\}\s*\n\s*module\.exports\s*=", insertion + "}\n\nmodule.exports =", text, flags=re.DOTALL)
    if updated == text:
        updated = re.sub(r"\}\s*$", insertion + "}\n", text, flags=re.DOTALL)
    write_text(page_file, updated)


def replace_method_body(page_file: Path, method_name: str, method_body: str) -> None:
    text = read_text(page_file)
    pattern = re.compile(rf"(?P<head>(?:async\s+)?{re.escape(method_name)}\s*\([^)]*\)\s*)\{{", flags=re.MULTILINE)
    match = pattern.search(text)
    if not match:
        append_method(page_file, method_name, [], method_body)
        return
    start = match.end() - 1
    depth = 0
    in_string = False
    quote = ""
    escape = False
    end = None
    for idx in range(start, len(text)):
        char = text[idx]
        if in_string:
            if escape:
                escape = False
            elif char == "\\":
                escape = True
            elif char == quote:
                in_string = False
            continue
        if char in {"'", '"', '`'}:
            in_string = True
            quote = char
            continue
        if char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                end = idx
                break
    if end is None:
        return
    replacement = match.group("head") + method_body
    updated = text[: match.start()] + replacement + text[end + 1 :]
    write_text(page_file, updated)
