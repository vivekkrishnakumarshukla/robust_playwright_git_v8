exports.checkOutPageLocators = {
  // locators for first name
  // locators for last name
  // locators for zip code
  // locators for continue button
  // locators for payment information label
  // locators for finish button
  // locators for back to home button,
  // Generated for step: enter first name
  firstNameInput: {"kind": "placeholder", "value": "First Name", "fallback": "#first-name"},
  // Generated for step: enter last name
  lastNameInput: {"kind": "placeholder", "value": "Last Name", "fallback": "#last-name", "options": {}},
  // Generated for step: enter zipcode
  enterZipcodeLocator: {"kind": "role", "role": "textbox", "options": {"name": "zipcode zipcode"}, "fallback": ""},
  // Generated for step: click continue button
  continueButton: {"kind": "role", "role": "button", "value": "Continue", "options": {"name": "Continue"}},
  // Generated for step: verify payment information label
  verifyPaymentInformationLabelLocator: {"kind": "text", "value": "payment information label payment information label", "options": {"exact": false}, "fallback": ""},
  // Generated for step: click finish button
  finishButton: {"kind": "testid", "value": "finish-button", "fallback": "[data-testid='finish-button'], [data-test='finish-button'], [data-qa='finish-button']", "options": {}},
  // Generated for step: click back home button
  backHomeButton: {"kind": "testid", "value": "back-home", "fallback": "[data-testid='back-home'], [data-test='back-home'], [data-qa='back-home']", "options": {}},
}
