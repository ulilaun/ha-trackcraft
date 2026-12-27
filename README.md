# TrackCraft für Home Assistant

*[English version](README.en.md)*

Bringt Werte aus [TrackCraft](https://github.com/ulilaun/trackcraft) nach Home Assistant. Die Integration liest nur und
spricht direkt mit deinem TrackCraft im Heimnetz, ohne Cloud.

> **Vor der ersten Veröffentlichung.** Alle geplanten Werte gehen, eine nummerierte Version gibt es noch nicht. Was
> später dazukommen kann, steht in den [Anforderungen](docs/anforderungen.md).

## Was es gibt

| Bereich im Zugang | Entitäten |
| :--- | :--- |
| Statistik | Distanz, Bewegungszeit, Höhenmeter und Anzahl der Aktivitäten, je für Woche, Monat und Jahr |
| Statistik | dieselben Werte je Sportart, wenn du sie unter **Konfigurieren** ankreuzt |
| Form | Fitness, Ermüdung, Form, Belastung der letzten 7 Tage |
| Plan | Kalender **Trainingsplan** und **Ziele** |
| Plan | nächste Einheit mit Datum und Dauer, nächstes Ziel mit Datum und Tagen bis dahin |
| Gesundheit | Gewicht, Körperfett, Körperwasser, Muskel- und Knochenmasse, BMI, Zeitpunkt der letzten Messung |
| Aktivitäten | letzte Aktivität mit Sportart, Beginn, Distanz und Bewegungszeit |

Welche Entitäten erscheinen, bestimmst du in TrackCraft über die Bereiche des Zugangs. Gibst du später einen Bereich
frei, kommen seine Entitäten von selbst dazu.

### Trainingsplan im Kalender

Einheiten stehen als ganztägige Termine im Kalender. Erledigte sind mit ✓ gekennzeichnet, ausgelassene fehlen. Der
Kalender **Trainingsplan** ist „an“, solange heute eine Einheit offen ist. Damit kannst du dich morgens erinnern lassen,
und nach dem Training ist Ruhe. Geplant wird weiterhin in TrackCraft, der Kalender ist nur zum Lesen.

### Gesundheitswerte

Sie erscheinen nur, wenn du im Zugang den Bereich **Gesundheit** freigibst. Jeder Sensor zeigt den Wert aus der letzten
Messung, die ihn enthält. Frühere Messungen übernimmt Home Assistant nicht, der Verlauf beginnt mit dem Einrichten.

Nutzt dein Sprachassistent ein Cloud-Modell, gehen die für ihn freigegebenen Werte an dessen Anbieter. Gib ihm die
Gesundheitswerte dann besser nicht frei.

## Voraussetzungen

- TrackCraft ab 1.5
- Home Assistant ab 2026.3 mit [HACS](https://hacs.xyz)
- Home Assistant erreicht TrackCraft unter dem Namen, den du auch im Browser benutzt.

## Installieren

[![In HACS öffnen](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=ulilaun&repository=ha-trackcraft&category=integration)

Auf den Button klicken, in HACS **Herunterladen** wählen und Home Assistant neu starten.

Ohne Button: in HACS über das Menü **Benutzerdefinierte Repositories** `https://github.com/ulilaun/ha-trackcraft` mit
dem Typ **Integration** hinzufügen. Ohne HACS: den Ordner `custom_components/trackcraft` nach `custom_components/` im
Konfigurationsordner von Home Assistant kopieren.

## Einrichten

1. In TrackCraft unter **Einstellungen → Zugänge** einen eigenen Zugang für Home Assistant anlegen und die gewünschten
   Bereiche aus der Tabelle oben freigeben. „Darf planen“ kann aus bleiben.
2. Den **Einrichtungscode** kopieren. Er enthält Adresse, Token und das Zertifikat deines TrackCraft und wird nur
   einmal angezeigt. Behandle ihn wie ein Passwort.
3. Auf den Button klicken, **Einrichtungscode einfügen** wählen und den Code einfügen.

[![Einrichtung starten](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=trackcraft)

Alle Sensoren und Kalender der freigegebenen Bereiche sind danach da.

**Ohne Code** gibst du Adresse, Token und bei einer eigenen CA den Inhalt ihres Zertifikats einzeln ein. Das brauchst du,
wenn TrackCraft hinter einem Reverse Proxy mit eigener CA läuft. Dann fehlt das Zertifikat im Code.

**Später ändern:** Sportarten und Abstand der Abfragen (zuerst 15 Minuten) über **Konfigurieren**, Adresse, Token und CA
über **Neu konfigurieren**.

## Gut zu wissen

- **Fehlt ein Wert, ist der Sensor unbekannt**, nicht 0. Im Studio gibt es zum Beispiel keine Distanz.
- **Zugang widerrufen?** Home Assistant bittet dann um den Code oder das Token eines neuen Zugangs. Die Sensoren und ihr Verlauf bleiben.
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
