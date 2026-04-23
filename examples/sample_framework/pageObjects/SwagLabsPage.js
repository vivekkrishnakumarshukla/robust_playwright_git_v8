exports.swagLabsPageLocators = {
  // Swag Labs | https://www.saucedemo.com/ | strategy=testid | Accepted usernames are: standard_user locked_out_user problem_user performance_g
  loginContainerLocator: {"kind": "testid", "value": "login-container", "fallback": "[data-testid='login-container'], [data-test='login-container'], [data-qa='login-container']"},
  // Swag Labs | https://www.saucedemo.com/ | strategy=testid | Username
  usernameInput: {"kind": "testid", "value": "username", "fallback": "[data-testid='username'], [data-test='username'], [data-qa='username']"},
  // Swag Labs | https://www.saucedemo.com/ | strategy=testid | Password
  passwordInput: {"kind": "testid", "value": "password", "fallback": "[data-testid='password'], [data-test='password'], [data-qa='password']"},
  // Swag Labs | https://www.saucedemo.com/ | strategy=testid | login-button
  loginButtonButton: {"kind": "testid", "value": "login-button", "fallback": "[data-testid='login-button'], [data-test='login-button'], [data-qa='login-button']"},
  // Swag Labs | https://www.saucedemo.com/ | strategy=testid | Accepted usernames are: standard_user locked_out_user problem_user performance_g
  loginCredentialsContainerLocator: {"kind": "testid", "value": "login-credentials-container", "fallback": "[data-testid='login-credentials-container'], [data-test='login-credentials-container'], [data-qa='login-credentials-container']"},
  // Swag Labs | https://www.saucedemo.com/ | strategy=testid | Accepted usernames are: standard_user locked_out_user problem_user performance_g
  loginCredentialsLocator: {"kind": "testid", "value": "login-credentials", "fallback": "[data-testid='login-credentials'], [data-test='login-credentials'], [data-qa='login-credentials']"},
  // Swag Labs | https://www.saucedemo.com/ | strategy=testid | Password for all users: secret_sauce
  loginPasswordLocator: {"kind": "testid", "value": "login-password", "fallback": "[data-testid='login-password'], [data-test='login-password'], [data-qa='login-password']"},
};
