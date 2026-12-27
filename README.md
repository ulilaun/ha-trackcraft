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
| Statistik | dieselben Werte je Sportart; zuerst deaktiviert, einzeln einschaltbar |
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
- Home Assistant ab 2026.3
- Home Assistant erreicht TrackCraft unter dem Namen, den du auch im Browser benutzt.

## Installieren

1. In HACS über das Menü **Benutzerdefinierte Repositories** `https://github.com/ulilaun/ha-trackcraft` mit dem Typ
   **Integration** hinzufügen und **TrackCraft** herunterladen. Ohne HACS: den Ordner `custom_components/trackcraft`
   nach `custom_components/` im Konfigurationsordner von Home Assistant kopieren.
2. Home Assistant neu starten.

## Einrichten

1. In TrackCraft unter **Einstellungen → Zugänge** einen eigenen Zugang für Home Assistant anlegen, die gewünschten
   Bereiche aus der Tabelle oben freigeben und das Token kopieren. „Darf planen“ kann aus bleiben.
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
