const { expect } = require('@playwright/test');
const { checkOutPageLocators } = require('../pageObjects/CheckOutPage');

class CheckOutPage {
  constructor(page) {
    this.page = page;
  }

  _resolveDefinition(definition) {
    if (!definition) return this.page.locator('body');
    if (typeof definition === 'string') return this.page.locator(definition);
    if (definition.kind === 'role') return this.page.getByRole(definition.role, definition.options || {});
    if (definition.kind === 'label') return this.page.getByLabel(definition.value);
    if (definition.kind === 'placeholder') return this.page.getByPlaceholder(definition.value);
    if (definition.kind === 'text') return this.page.getByText(definition.value, definition.options || {});
    if (definition.kind === 'testid') return this.page.locator(definition.fallback || `[data-testid="${definition.value}"]`);
    return this.page.locator(definition.fallback || definition.value || 'body');
  }

  _resolveByKey(key) {
    return this._resolveDefinition(checkOutPageLocators[key]);
  }

  async enterFirstName(value) {
    await this._resolveByKey('firstNameInput').fill(value);
  }

  async enterLastName(value) {
    await this._resolveByKey('lastNameInput').fill(value);
  }

  async enterZipcode(value) {
    await this._resolveByKey('enterZipcodeLocator').fill(value);
  }

  async clickContinueButton() {
    await this._resolveByKey('continueButton').click();
  }

  async verifyPaymentInformationLabel(expectedText) {
    await expect(this._resolveByKey('verifyPaymentInformationLabelLocator')).toContainText(expectedText || "payment information label payment information label");
  }

  async clickFinishButton() {
    await this._resolveByKey('finishButton').click();
  }

  async clickBackHomeButton() {
    await this._resolveByKey('backHomeButton').click();
  }
}

module.exports = { CheckOutPage };
