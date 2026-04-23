exports.loginPageLocators = {
  // Existing stable auth locators
  // locator for username input
  // locator for password input
  // locator for login button,
  // Generated for step: enter username
  usernameInput: {"kind": "placeholder", "value": "Username", "fallback": "#user-name", "options": {}},
  // Generated for step: enter password
  passwordInput: {"kind": "placeholder", "value": "Password", "fallback": "#password", "options": {}},
  // Generated for step: open
  loginButton: {"kind": "testid", "value": "login-button", "fallback": "[data-testid='login-button'], [data-test='login-button'], [data-qa='login-button']", "options": {}},
};
