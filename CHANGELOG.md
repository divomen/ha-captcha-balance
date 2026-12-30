# Changelog

All notable changes to this project will be documented in this file.

## [1.4.1] - 2026-12-30

### Fixed
- The API key is hidden while it is typed, when adding a service, on re-authentication and in **Reconfigure**

## [1.4.0] - 2026-12-17

### Added
- When the service rejects the API key, Home Assistant asks for a new one
- The API key can be changed with **Reconfigure**, without deleting the entry
- A new 2Captcha entry gets the currency label USD; RuCaptcha keeps RUB

### Changed
- The balance is read every 15 minutes; the update interval is no longer an option. Existing entries switch to 15 minutes. To read more often, call `homeassistant.update_entity` from an automation
- The add form asks only for the service and the API key; the currency label is set in the options
- Uses the current balance API (`POST /getBalance`) through the Home Assistant HTTP session; the API key is no longer part of the URL
- Only network failures are retried within one update; API errors such as an IP ban are not
- The sensor is no longer a diagnostic entity, so it appears on generated dashboards
- The device is shown as a service
- The `last_update_success` attribute is removed: when an update fails the sensor is unavailable

### Removed
- `info.md`: HACS shows README.md

## [1.3.1] - 2026-12-17

### Added
- Integration icon, shown in Home Assistant 2026.3 and newer and in the Marketplace

## [1.3.0] - 2026-12-16

Requires Home Assistant 2025.8 or newer.

### Fixed
- The options form failed to open
- The configured update interval was ignored: the balance was read every minute
- The sensor did not appear if the service was unreachable while Home Assistant started; setup is now retried
- RuCaptcha and 2Captcha could not be used at the same time
- Forms showed raw field names instead of labels
- An IP ban or another API error was reported as an invalid API key
- One failure was logged up to three times on every update

### Changed
- Only one entry per service can be added
- The sensor has a new internal unique id; its entity id, history and settings are kept

### Upgrade notes
- If both services are configured, check which one the old sensor shows: on 1.2.x they shared one sensor
- To replace the API key, first update and start Home Assistant once with the entry enabled, then delete the entry and add it again. Deleting it on 1.2.x loses the entity id
- To go back to 1.2.x, restore a Home Assistant backup. A plain downgrade creates a second sensor and the original one stops updating; after updating again, delete the second sensor by hand

## [1.2.1] - 2025-07-10

### Fixed
- HACS and hassfest validation errors

## [1.2.0] - 2025-07-10

### BREAKING CHANGES
- Changed integration domain from `rucaptcha` to `captcha_balance`
- Renamed directory from `custom_components/rucaptcha/` to `custom_components/captcha_balance/`
- Updated GitHub repository URLs
- Existing installations require migration (remove old, install new)

## [1.1.0] - 2025-07-10

### Added
- Support for both RuCaptcha and 2Captcha services
- Service selection during setup
- Dynamic sensor naming based on selected service
- Options flow for reconfiguration
- Retry logic with exponential backoff
- Dynamic icons based on balance level
- Device registry support
- Enhanced error handling

## [1.0.0] - 2025-07-09

### Added
- Initial release of RuCaptcha Home Assistant integration
- Balance monitoring sensor with 1-minute update interval
- Configuration flow for easy setup
- Support for RuCaptcha API key authentication
- Error handling for API failures
- HACS compatibility
