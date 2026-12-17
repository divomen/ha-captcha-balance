"""Constants for the RuCaptcha / 2Captcha integration."""
from datetime import timedelta

DOMAIN = "captcha_balance"

CURRENCIES = ["RUB", "EUR", "USD"]

API_DOMAINS = {
    "rucaptcha.com": "RuCaptcha",
    "2captcha.com": "2Captcha",
}

DEFAULT_API_DOMAIN = "rucaptcha.com"

# The currency label a new entry gets; it can be changed in the options.
DEFAULT_CURRENCIES = {
    "rucaptcha.com": "RUB",
    "2captcha.com": "USD",
}

UPDATE_INTERVAL = timedelta(minutes=15)
