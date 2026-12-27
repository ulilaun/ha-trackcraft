# TrackCraft for Home Assistant

*[Deutsche Fassung](README.md)*

Brings values from [TrackCraft](https://github.com/ulilaun/trackcraft) into Home Assistant. The integration only reads
and talks directly to your TrackCraft at home, without any cloud.

> **Before the first release.** All planned values work, but there is no numbered version yet. The
> [requirements (German)](docs/anforderungen.md) list what may follow later.

## What you get

| Area of the access | Entities |
| :--- | :--- |
| Statistics | Distance, moving time, elevation gain and number of activities, each for week, month and year |
| Statistics | The same values per sport, if you tick it under **Configure** |
| Form | Fitness, fatigue, form, load of the last 7 days |
| Plan | Calendars **Training plan** and **Goals** |
| Plan | Next session with date and duration, next goal with date and days left |
| Health | Weight, body fat, body water, muscle and bone mass, BMI, time of the last measurement |
| Activities | Last activity with sport, start, distance and moving time |

The areas you grant to the access in TrackCraft decide which entities appear. If you grant another area later, its
entities are added automatically.

### Training plan in the calendar

Sessions are all-day events. Completed ones are marked with ✓, skipped ones are left out. The calendar **Training plan**
is "on" as long as a session is still open today. Use it for a reminder in the morning that stays quiet once you have
trained. You still plan in TrackCraft; the calendar is read-only.

### Health values

They only appear if you grant the area **Health** to the access. Each sensor shows the value from the latest measurement
that contains it. Home Assistant does not take over earlier measurements; its history starts when you set this up.

If your voice assistant uses a cloud model, the values you expose to it go to its provider. Better not expose health
values in that case.

## Requirements

- TrackCraft 1.5 or later
- Home Assistant 2026.3 or later with [HACS](https://hacs.xyz)
- Home Assistant reaches TrackCraft under the same name you use in the browser.

## Install

[![Open in HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=ulilaun&repository=ha-trackcraft&category=integration)

Click the button, choose **Download** in HACS and restart Home Assistant.

Without the button: in HACS, open **Custom repositories** from the menu and add
`https://github.com/ulilaun/ha-trackcraft` with the type **Integration**. Without HACS: copy the folder
`custom_components/trackcraft` to `custom_components/` in the configuration folder of Home Assistant.

## Set up

1. In TrackCraft, create a separate access for Home Assistant under **Settings → Access tokens** and grant the areas you
   want from the table above. "May plan" can stay off.
2. Copy the **setup code**. It contains the address, the token and the certificate of your TrackCraft and is shown only
   once. Treat it like a password.
3. Click the button, choose **Paste setup code** and paste the code.

[![Start the setup](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=trackcraft)

All sensors and calendars of the granted areas are there afterwards.

**Without the code**, enter the address, the token and, with your own CA, the content of its certificate one by one. You
need this if TrackCraft runs behind a reverse proxy with its own CA. The code has no certificate then.

**Change it later:** sports and polling interval (15 minutes at first) with **Configure**; address, token and CA with
**Reconfigure**.

## Good to know

- **A missing value makes the sensor unknown**, not 0. The gym, for example, has no distance.
- **Access revoked?** Home Assistant asks for the code or token of a new access. Your sensors and their history are kept.
- **Reporting a bug:** the downloadable diagnostics contain neither address and token nor training values.

## Contributing

Please report questions and bugs as an [issue](../../issues). Run the tests with:

```sh
pip install pytest-homeassistant-custom-component -r requirements-test.txt
ruff check . && ruff format --check . && pytest
```

Do not commit real training data, host names or tokens.

## License

[AGPL-3.0-or-later](LICENSE), like TrackCraft.
