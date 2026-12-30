# RuCaptcha / 2Captcha Home Assistant Integration

This custom integration shows the balance of your RuCaptcha or 2Captcha account as a sensor in Home Assistant, so you can get notified before it runs out. Both services are from the same company and use the same API.

Requires Home Assistant 2025.8 or newer.

## Installation

**Home Assistant 2026.11 and newer (Marketplace)**
1. Go to Settings > Marketplace and search for "RuCaptcha / 2Captcha balance"
2. Open the repository and select **Install**

**Older versions with HACS**
1. In HACS, search for "RuCaptcha / 2Captcha balance"
2. Open the repository, select **Download**, then restart Home Assistant

**If the search does not find it**, add the repository by its address, then install it as above:
- Marketplace: select **Add from link**, enter `divomen/ha-captcha-balance` and select **Add**
- HACS: open the three-dots menu, select **Custom repositories** and add `https://github.com/divomen/ha-captcha-balance` with the type **Integration**

**By hand:** copy `custom_components/captcha_balance` into your `custom_components` directory and restart Home Assistant.

## Configuration

Go to Settings > Devices & services > **Add integration**, search for "RuCaptcha" and enter:
- the service: RuCaptcha or 2Captcha
- your API key, from your account dashboard

You can add one entry per service. The balance is read every 15 minutes.

The currency is only a label: the service returns the balance in the currency of your account. New entries get RUB for RuCaptcha and USD for 2Captcha; change it in the entry's options. After a change, confirm the new unit in Developer tools > Statistics, or Home Assistant stops the long-term statistics of the sensor.

To change the API key, open the entry's menu and select **Reconfigure**. If the service rejects the key, Home Assistant marks the entry as needing attention and asks for a new key.

## Sensor

The sensor is `sensor.rucaptcha_balance` or `sensor.2captcha_balance`. Its icon and its `balance_status` attribute show the level: `low` below 10, `medium` below 100, `high` otherwise.

## Usage in automations

Notify when the balance gets low. Replace the entity id and the threshold with your own:

```yaml
triggers:
  - trigger: numeric_state
    entity_id: sensor.rucaptcha_balance
    below: 100
actions:
  - action: notify.notify
    data:
      message: >
        Captcha balance is low:
        {{ states('sensor.rucaptcha_balance') }}
        {{ state_attr('sensor.rucaptcha_balance', 'unit_of_measurement') }}
```

To read the balance more often than every 15 minutes, call `homeassistant.update_entity` from an automation:

```yaml
triggers:
  - trigger: time_pattern
    minutes: "/5"
actions:
  - action: homeassistant.update_entity
    target:
      entity_id: sensor.rucaptcha_balance
```

## Troubleshooting

If the sensor shows as unavailable:
1. Check that the API key belongs to the selected service
2. Check the internet connection of Home Assistant
3. Check the Home Assistant logs. If the setup failed, the reason is on the integration's page in Settings > Devices & services
4. After a failed update the balance is read again at the next interval; reload the entry to read it at once
