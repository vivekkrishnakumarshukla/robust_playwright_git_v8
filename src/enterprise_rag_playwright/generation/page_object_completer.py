from __future__ import annotations

import json
import re
from pathlib import Path
from typing import List

from enterprise_rag_playwright.framework.patcher import (
    append_locator,
    append_method,
    ensure_expect_import,
    ensure_locator_import,
    ensure_page_file,
    replace_method_body,
)
from enterprise_rag_playwright.generation.prompt_library import METHOD_COMPLETION_SYSTEM, METHOD_COMPLETION_USER_TEMPLATE
from enterprise_rag_playwright.models.domain import LocatorCandidate, PageMethod, StepAction
from enterprise_rag_playwright.providers.base import LLMProvider
from enterprise_rag_playwright.utils.files import read_text


def _default_method_name(step: StepAction) -> str:
    base = step.target or step.expected or step.raw_text
    tokens = re.findall(r"[A-Za-z0-9]+", base)
    if not tokens:
        return f"{step.action}Action"
    camel = "".join(token.capitalize() for token in tokens[:5])
    prefix = {
        "fill": "enter",
        "click": "click",
        "select": "select",
        "navigate": "open",
        "assert_text": "verify",
        "assert_title": "verify",
        "wait": "waitFor",
        "check": "check",
        "uncheck": "uncheck",
    }.get(step.action, "handle")
    return f"{prefix}{camel}"


def _locator_key_for_method(method_name: str) -> str:
    base = re.sub(r"[^A-Za-z0-9]+", "_", method_name).strip("_")
    if not base:
        base = "generatedLocator"
    return base[0].lower() + base[1:] + "Locator"


def _descriptor_from_candidate(candidate: LocatorCandidate) -> dict:
    summary = candidate.element_summary or {}
    if candidate.strategy == "testid" and summary.get("test_id"):
        test_id = summary.get("test_id")
        return {"kind": "testid", "value": test_id, "fallback": f"[data-testid='{test_id}'], [data-test='{test_id}'], [data-qa='{test_id}']"}
    if candidate.strategy == "label" and summary.get("label"):
        return {"kind": "label", "value": summary.get("label"), "fallback": summary.get("css_path") or ""}
    if candidate.strategy == "role" and summary.get("role"):
        name = summary.get("text") or summary.get("label") or summary.get("placeholder") or ""
        return {"kind": "role", "role": summary.get("role"), "options": {"name": name}, "fallback": summary.get("css_path") or ""}
    if candidate.strategy == "placeholder" and summary.get("placeholder"):
        return {"kind": "placeholder", "value": summary.get("placeholder"), "fallback": summary.get("css_path") or ""}
    if summary.get("css_path"):
        return {"kind": "selector", "value": summary.get("css_path")}
    if candidate.locator and not candidate.locator.startswith("page."):
        return {"kind": "selector", "value": candidate.locator}
    return {"kind": "selector", "value": "body"}


def _heuristic_locator_definition(step: StepAction) -> dict:
    phrase = re.sub(r"^(click|tap|press|enter|type|fill|select|choose|verify|assert|check|uncheck|wait for)\s+", "", step.target or step.expected or step.raw_text, flags=re.IGNORECASE).strip()
    phrase = re.sub(r"\s+", " ", phrase)
    if step.action in {"click", "check", "uncheck"}:
        role = "checkbox" if any(token in phrase.lower() for token in ["checkbox", "remember", "accept", "agree"]) else "button"
        return {"kind": "role", "role": role, "options": {"name": phrase or step.raw_text}, "fallback": ""}
    if step.action == "fill":
        return {"kind": "role", "role": "textbox", "options": {"name": phrase or step.raw_text}, "fallback": ""}
    if step.action == "select":
        return {"kind": "role", "role": "combobox", "options": {"name": phrase or step.raw_text}, "fallback": ""}
    if step.action == "assert_text":
        return {"kind": "text", "value": step.expected or phrase or step.raw_text, "options": {"exact": False}, "fallback": ""}
    return {"kind": "selector", "value": "body"}


def _build_method_body(step: StepAction, locator_key: str) -> str:
    if step.action == "navigate":
        body_lines = ["{", "    await this.page.goto(url);", "    await this.page.waitForLoadState('domcontentloaded');"]
        if step.expected:
            body_lines.append(f"    await expect(this.page).toHaveTitle(new RegExp({json.dumps(step.expected)}, 'i'));")
        body_lines.append("  }")
        return "\n".join(body_lines)
    if step.action == "assert_title":
        expected = step.expected or step.raw_text
        return "\n".join(["{", f"    await expect(this.page).toHaveTitle(new RegExp({json.dumps(expected)}, 'i'));", "  }"])
    if step.action == "assert_text":
        expected = step.expected or step.raw_text
        return "\n".join(["{", f"    await expect(this._resolveByKey('{locator_key}')).toContainText(expectedText || {json.dumps(expected)});", "  }"])
    if step.action == "fill":
        return "\n".join(["{", f"    await this._resolveByKey('{locator_key}').fill(value);", "  }"])
    if step.action == "select":
        return "\n".join(["{", f"    await this._resolveByKey('{locator_key}').selectOption({{ label: value }});", "  }"])
    if step.action == "wait":
        return "\n".join(["{", f"    await this._resolveByKey('{locator_key}').waitFor();", "  }"])
    if step.action == "check":
        return "\n".join(["{", f"    await this._resolveByKey('{locator_key}').check();", "  }"])
    if step.action == "uncheck":
        return "\n".join(["{", f"    await this._resolveByKey('{locator_key}').uncheck();", "  }"])
    return "\n".join(["{", f"    await this._resolveByKey('{locator_key}').click();", "  }"])


def complete_or_create_method(
    provider: LLMProvider,
    step: StepAction,
    class_name: str,
    page_file: Path,
    locator_file: Path,
    existing_method: PageMethod | None,
    locator_candidates: List[LocatorCandidate],
) -> dict:
    ensure_page_file(page_file, locator_file)
    locator_export_name = ensure_locator_import(page_file, locator_file)
    style_context = read_text(page_file)[:4000]
    method_signature = f"async {existing_method.method_name}({', '.join(existing_method.parameters)})" if existing_method else f"async {_default_method_name(step)}(value)"
    comments = existing_method.comments if existing_method else []
    locator_key = _locator_key_for_method(existing_method.method_name if existing_method else _default_method_name(step))
    locator_text = read_text(locator_file) if locator_file.exists() else ""
    existing_locator_keys = re.findall(r"\b([A-Za-z_][A-Za-z0-9_]*)\s*:", locator_text)

    payload = None
    if locator_candidates:
        for _ in range(3):
            try:
                payload = provider.complete_json(
                    METHOD_COMPLETION_SYSTEM,
                    METHOD_COMPLETION_USER_TEMPLATE.format(
                        class_name=class_name,
                        method_signature=method_signature,
                        style_context=style_context,
                        step_json=json.dumps(step.to_dict(), indent=2),
                        locator_json=json.dumps([item.to_dict() for item in locator_candidates], indent=2),
                        existing_locator_keys=", ".join(existing_locator_keys),
                        comments="\n".join(comments),
                    ),
                )
                if payload:
                    break
            except Exception:
                payload = None

    if payload and isinstance(payload, dict):
        locator_key = payload.get("locator_key") or locator_key
        locator_definition = payload.get("locator_definition") or _descriptor_from_candidate(locator_candidates[0])
        method_name = existing_method.method_name if existing_method else payload.get("method_name") or _default_method_name(step)
        method_body = payload.get("method_body") or _build_method_body(step, locator_key)
        explanation = payload.get("explanation", "LLM completed page method using live DOM locator candidate.")
    else:
        locator_definition = _descriptor_from_candidate(locator_candidates[0]) if locator_candidates else _heuristic_locator_definition(step)
        method_name = existing_method.method_name if existing_method else _default_method_name(step)
        method_body = _build_method_body(step, locator_key)
        explanation = "Deterministic page method generated and locator stored in pageObjects."

    append_locator(locator_file, locator_key, locator_definition, comment=f"Generated for step: {step.raw_text}")
    if "expect(" in method_body:
        ensure_expect_import(page_file)
    if existing_method:
        replace_method_body(page_file, existing_method.method_name, method_body)
        method_name = existing_method.method_name
    else:
        if step.action in {"fill", "select"}:
            params = ["value"]
        elif step.action == "assert_text":
            params = ["expectedText"]
        elif step.action == "navigate":
            params = ["url"]
        else:
            params = []
        append_method(page_file, method_name, params, method_body)
    return {
        "locator_key": locator_key,
        "locator_definition": locator_definition,
        "method_name": method_name,
        "method_body": method_body,
        "explanation": explanation,
        "locator_export_name": locator_export_name,
    }
