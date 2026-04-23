# Enterprise Playwright RAG (strict reuse-first framework split)

This repo enforces the following contract end to end:

- `pageObjects/` contains **locators only**
- `pages/` contains **methods/functions only**
- generated tests call **page methods only**
- tests do **not** hardcode locators
- DOM crawling and optional Playwright codegen feed the locator catalog written into `pageObjects/`
- if a reusable method/locator does not exist, the system creates the right `pageObjects/<Page>.js` and `pages/<Page>.js` pair
- after generation, the repo runs a quick **self-heal** pass to catch and repair syntax issues

## Supported flow

1. Index the existing framework
2. Crawl the AUT in Playwright headless mode
3. Optionally guide discovery with seed routes and click plans
4. Materialize locator catalogs into `pageObjects/`
5. Scaffold and complete methods inside `pages/`
6. Generate Playwright tests that call those page methods
7. Run self-heal and write coverage / locator audit reports

## Commands

```bash
python -m venv venv
venv\Scripts\activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m pip install -e .
playwright install
python -m enterprise_rag_playwright.cli index-framework --framework-dir examples/sample_framework --workspace workspace
python -m enterprise_rag_playwright.cli scan-dom --base-url https://www.saucedemo.com/ --workspace workspace
python -m enterprise_rag_playwright.cli prepare-framework --framework-dir examples/sample_framework --workspace workspace --output-dir output/generated
python -m enterprise_rag_playwright.cli generate-tests --framework-dir examples/sample_framework --testcase-file examples/functional_testcases/login_and_new_button.md --workspace workspace --output-dir output/generated
```

## Authenticated crawl

If you need authenticated pages, create storage state first:

```bash
mkdir -p playwright/.auth
npx playwright codegen https://www.saucedemo.com/ --save-storage=playwright/.auth/storageState.json
python -m enterprise_rag_playwright.cli scan-dom --base-url https://www.saucedemo.com/ --storage-state playwright/.auth/storageState.json --workspace workspace
```

Playwright documents `--save-storage` for recording auth state and recommends resilient locators such as role, text, label, and test-id locators.

## Codegen merge

If you walk the app manually with Playwright codegen, merge the recording into the framework with:

```bash
python -m enterprise_rag_playwright.cli merge-codegen --recorded-file path/to/recorded.js --page-file examples/sample_framework/pages/DashboardPage.js --locator-file examples/sample_framework/pageObjects/DashboardPage.js --method-name dashboardWalkthrough
```

This merge flow stores locator definitions in `pageObjects/` and adds executable methods to `pages/`.

## Self-heal

Run a post-generation repair pass at any time:

```bash
python -m enterprise_rag_playwright.cli self-heal --framework-dir examples/sample_framework --workspace workspace --output-dir output/generated
```

## Output expectations

- `examples/sample_framework/pageObjects/*.js` -> locator catalogs only
- `examples/sample_framework/pages/*.js` -> executable page methods only
- `output/generated/tests/*.spec.js` -> generated tests that import from `pages/`
- `output/generated/self_heal_report.json` -> syntax/self-heal results
- `output/generated/locator_coverage_audit.json` -> pages with missing locator coverage
- `workspace/dom/locator_report.*` -> route + locator inventory

## Provider switch

The repo keeps OpenAI and Azure OpenAI switchable through the same Python client pattern, using Azure `base_url` / deployment settings when Azure mode is enabled. Microsoft documents this endpoint-switching approach, and Azure OpenAI is supported by the modern OpenAI Python library.
