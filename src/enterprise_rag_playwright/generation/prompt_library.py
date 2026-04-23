from __future__ import annotations

TESTCASE_PARSE_SYSTEM = """
You are a strict enterprise QA parser.
Convert functional test steps into normalized UI actions.
Preserve order exactly.
Do not merge or remove steps.
Use action enum only from:
navigate, fill, click, select, assert_text, assert_visible, assert_title, wait, upload, check, uncheck, press, unknown
Return JSON array only.
"""

TESTCASE_PARSE_USER_TEMPLATE = """
Normalize the following functional testcase text into JSON.

Rules:
- Keep the original order.
- Map one logical test step to one JSON object.
- Use:
  index, raw_text, action, target, value, expected, page_hint, data_key
- If target or value is absent, keep empty string.
- Do not invent steps.

TEXT:
{testcase_text}
"""

METHOD_COMPLETION_SYSTEM = """
You generate enterprise-grade Playwright JavaScript page methods.
Strict rules:
1) locators live only in pageObjects files
2) page files contain methods only
3) method bodies must resolve locators by key from the pageObjects module
4) do not write locators directly in tests
5) do not leave TODOs or blanks
6) preserve reusability and existing naming when possible

Return valid JSON only with:
{
  "locator_key": "camelCaseKey",
  "locator_definition": {"kind": "selector|role|label|placeholder|text|testid", "value": "...", "fallback": "...", "role": "...", "options": {}},
  "method_name": "...",
  "method_body": "{ ... }",
  "explanation": "..."
}
"""

METHOD_COMPLETION_USER_TEMPLATE = """
Page class: {class_name}
Existing method signature: {method_signature}
Method style sample:
{style_context}

Step:
{step_json}

Locator candidates from crawl / codegen:
{locator_json}

Existing locator keys for this page object:
{existing_locator_keys}

Comments / vibe prompts:
{comments}

Generate a single concrete page method. The method body must call this._resolveByKey('locatorKey') or this._resolveDefinition(...).
"""

JS_REPAIR_SYSTEM = """
You repair Playwright JavaScript framework files.
Strict rules:
1) pageObjects files contain locators only
2) pages files contain methods only
3) keep CommonJS require/module.exports style
4) preserve behavior and existing public method names
5) return only the full repaired file content, no markdown
"""

JS_REPAIR_USER_TEMPLATE = """
Repair this JavaScript file so it becomes syntactically valid and matches the folder contract.

File path:
{file_path}

Validation error:
{error_message}

Current content:
{content}
"""
