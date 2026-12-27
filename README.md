# TrackCraft für Home Assistant

*[English version](README.en.md)*

Bringt Werte aus [TrackCraft](https://github.com/ulilaun/trackcraft) nach Home Assistant. Die Integration liest nur und
spricht direkt mit deinem TrackCraft im Heimnetz, ohne Cloud.

> **Noch nicht fertig.** Trainingsumfang und Form gehen. Trainingsplan mit Kalender, Gesundheitswerte und die letzte
> Aktivität folgen, siehe [Anforderungen](docs/anforderungen.md#10-reihenfolge). Bis dahin gibt es dafür die
> [Sensoren aus einer YAML-Datei](https://github.com/ulilaun/trackcraft/blob/main/docs/anleitungen/home-assistant.md).

## Was es gibt

| Bereich im Zugang | Sensoren |
| :--- | :--- |
| Statistik | Distanz, Bewegungszeit, Höhenmeter und Anzahl der Aktivitäten, je für Woche, Monat und Jahr |
| Statistik | dieselben Werte je Sportart; zuerst deaktiviert, einzeln einschaltbar |
| Form | Fitness, Ermüdung, Form, Belastung der letzten 7 Tage |

Welche Sensoren erscheinen, bestimmst du in TrackCraft über die Bereiche des Zugangs. Gibst du später einen Bereich
frei, kommen seine Sensoren von selbst dazu.

## Voraussetzungen

- TrackCraft ab 1.5
- Home Assistant ab 2026.3
- Home Assistant erreicht TrackCraft unter dem Namen, den du auch im Browser benutzt.

## Installieren

1. In HACS über das Menü **Benutzerdefinierte Repositories** `https://github.com/ulilaun/ha-trackcraft` mit dem Typ
   **Integration** hinzufügen und **TrackCraft** herunterladen. Ohne HACS: den Ordner `custom_components/trackcraft`
   nach `custom_components/` im Konfigurationsordner von Home Assistant kopieren.
2. Home Assistant neu starten.

## Einrichten

1. In TrackCraft unter **Einstellungen → Zugänge** einen eigenen Zugang für Home Assistant anlegen, **Statistik** und
   **Form** freigeben und das Token kopieren. „Darf planen“ kann aus bleiben.
2. In Home Assistant unter **Einstellungen → Geräte & Dienste → Integration hinzufügen** **TrackCraft** wählen.
3. Adresse und Token eintragen. Hat TrackCraft sein Zertifikat selbst ausgestellt, auch den Inhalt der Datei
   `TrackCraft-CA.crt` einfügen. Das ist die Datei, die du auf dem Handy installiert hast.

Den Abstand der Abfragen (zuerst 15 Minuten) änderst du über **Konfigurieren**, Adresse, Token und CA über
**Neu konfigurieren**.

## Gut zu wissen

- **Fehlt ein Wert, ist der Sensor unbekannt**, nicht 0. Im Studio gibt es zum Beispiel keine Distanz.
- **Zugang widerrufen?** Home Assistant bittet dann um ein neues Token. Die Sensoren und ihr Verlauf bleiben.
- **Fehler melden:** Die herunterladbaren Diagnosedaten enthalten weder Adresse und Token noch Trainingswerte.

## Mitmachen

Fragen und Fehler bitte als [Issue](../../issues). Tests laufen mit:

```sh
pip install pytest-homeassistant-custom-component -r requirements-test.txt
ruff check . && ruff format --check . && pytest
```

Keine echten Trainingsdaten, Hostnamen oder Token ins Repository.

## Lizenz

[AGPL-3.0-or-later](LICENSE), wie TrackCraft.
