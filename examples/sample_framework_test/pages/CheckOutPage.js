const { expect } = require('@playwright/test');
const { dashboardPageLocators } = require('../pageObjects/CheckOutPage');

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
    if (definition.kind === 'testid') return this.page.locator(definition.fallback || `[data-testid=\"${definition.value}\"]`);
    return this.page.locator(definition.fallback || definition.value || 'body');
  }

  _resolveByKey(key) {
    return this._resolveDefinition(checkOutPageLocators[key]);
  }

  
  async enterFirstName(value) {
    // enter first name
  }
  async enterLastName(value) {
    // enter last name
  }
  async enterZipcode(value) {
    // enter zip code
  }
  
  async clickContinueButton() {
    // click continue button
  }

  async verifyPaymentInformationLabel(){
    // verify payment information label
  }
  async clickFinishButton() {
    // click finish button
  }
  async clickBackHomeButton() {
    // click back home button   
  }

}

module.exports = { CheckOutPage };