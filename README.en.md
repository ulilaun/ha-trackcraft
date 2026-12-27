# TrackCraft for Home Assistant

*[Deutsche Fassung](README.md)*

Brings values from [TrackCraft](https://github.com/ulilaun/trackcraft) into Home Assistant. The integration only reads
and talks directly to your TrackCraft at home, without any cloud.

> **Not finished yet.** Training volume and form work. The training plan with a calendar, health values and the latest
> activity will follow, see the [requirements (German)](docs/anforderungen.md#10-reihenfolge). Until then, use the
> [sensors from a YAML file](https://github.com/ulilaun/trackcraft/blob/main/docs/anleitungen/home-assistant.en.md).

## What you get

| Area of the access | Sensors |
| :--- | :--- |
| Statistics | Distance, moving time, elevation gain and number of activities, each for week, month and year |
| Statistics | The same values per sport; disabled at first, enable the ones you want |
| Form | Fitness, fatigue, form, load of the last 7 days |

The areas you grant to the access in TrackCraft decide which sensors appear. If you grant another area later, its
sensors are added automatically.

## Requirements

- TrackCraft 1.5 or later
- Home Assistant 2026.3 or later
- Home Assistant reaches TrackCraft under the same name you use in the browser.

## Install

1. In HACS, open **Custom repositories** from the menu, add `https://github.com/ulilaun/ha-trackcraft` with the type
   **Integration**, and download **TrackCraft**. Without HACS: copy the folder `custom_components/trackcraft` to
   `custom_components/` in the configuration folder of Home Assistant.
2. Restart Home Assistant.

## Set up

1. In TrackCraft, create a separate access for Home Assistant under **Settings → Access tokens**, grant **Statistics**
   and **Form**, and copy the token. "May plan" can stay off.
2. In Home Assistant, go to **Settings → Devices & services → Add integration** and choose **TrackCraft**.
3. Enter the address and the token. If TrackCraft issued its own certificate, also paste the content of the file
   `TrackCraft-CA.crt`. It is the file you installed on your phone.

Change the polling interval (15 minutes at first) with **Configure**, and address, token and CA with **Reconfigure**.

## Good to know

- **A missing value makes the sensor unknown**, not 0. The gym, for example, has no distance.
- **Access revoked?** Home Assistant asks for a new token. Your sensors and their history are kept.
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
