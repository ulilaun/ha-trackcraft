# Anforderungen

Stand 27.12.2026. Die Schritte 1 bis 3 (siehe [Reihenfolge](#10-reihenfolge)) sind gebaut. Ausgangspunkt ist [ulilaun/trackcraft#151](https://github.com/ulilaun/trackcraft/issues/151).
„Muss“ gehört in die erste Fassung, „Später“ ausdrücklich nicht.

## 1. Ziel

Wer TrackCraft im Heimnetz betreibt, richtet die Integration in wenigen Minuten in der Oberfläche von Home Assistant
ein und nutzt die Werte in Dashboards, Automationen und über Assist. TrackCraft bleibt die einzige Quelle der
Wahrheit; die Integration rechnet keine Kennzahlen selbst.

**Nicht das Ziel:** Trainingsdaten nach Home Assistant kopieren, Aktivitäten importieren, Strecken oder Positionen
anzeigen, freie Fragen an ein Sprachmodell (dafür gibt es `trackcraft mcp`).

## 2. Verbindung und Einrichtung

| Nr. | Anforderung | Stufe |
| :--- | :--- | :--- |
| V1 | Einrichtung in der Oberfläche, kein YAML: mit dem Einrichtungscode aus TrackCraft (Adresse, Token und CA in einem Text) oder mit einzelnen Werten. | Muss |
| V2 | Nur REST-API (`/api/v1`) mit dem Token eines TrackCraft-Zugangs als `Authorization: Bearer`. Kein MCP. | Muss |
| V3 | Das Zertifikat wird geprüft, bei eigener CA gegen die angegebene CA. Einen Schalter zum Abschalten der Prüfung gibt es nicht. Ohne CA-Angabe gelten die öffentlichen CAs. | Muss |
| V4 | Beim Einrichten prüft `GET /access` Adresse und Token. Jede Fehlerursache hat eine eigene Meldung: Name nicht auflösbar, nicht erreichbar, Zertifikat, Token ungültig (401), Name nicht in `allowed_origins` (403 `host_not_allowed`), TrackCraft zu alt. | Muss |
| V5 | Wird das Token widerrufen, startet Home Assistant die erneute Anmeldung, statt nur Fehler zu protokollieren. | Muss |
| V6 | Adresse, Token und CA lassen sich später ändern, ohne die Entitäten zu verlieren, auch wenn das neue Token zu einem neuen Zugang gehört. | Muss |
| V7 | Derselbe Zugang lässt sich nicht zweimal einrichten (eindeutig über die `id` aus `GET /access`). | Muss |
| V8 | TrackCraft im Heimnetz automatisch finden. | Später |

## 3. Welche Entitäten es gibt

Die Freigaben des Zugangs bestimmen den Umfang: Nur für Bereiche aus `usable_areas` (`GET /access`) entstehen
Entitäten. Kommt ein Bereich dazu, erscheinen sie ohne neue Einrichtung; fällt einer weg, sind sie nicht verfügbar.

| Nr. | Bereich | Entitäten | Quelle | Stufe |
| :--- | :--- | :--- | :--- | :--- |
| E1 | Statistik | Distanz, Bewegungszeit, Höhenmeter und Anzahl, je für Woche, Monat und Jahr, über alle Sportarten | `GET /stats/dashboard` | Muss |
| E2 | Statistik | dieselben Werte je Sportart, nur für die in den Optionen gewählten | `GET /stats/dashboard` | Muss |
| E3 | Form | Fitness, Ermüdung, Form, Belastung der letzten 7 Tage | `GET /form` | Muss |
| E4 | Plan | Kalender mit den geplanten Einheiten als ganztägigen Terminen; Ziele als eigener Kalender | `GET /plan` | Muss |
| E5 | Plan | nächste offene Einheit (Titel, Datum, Dauer), nächstes Ziel (Name, Datum) und Tage bis dahin | `GET /plan` | Muss |
| E6 | Gesundheit | Gewicht, Körperfett, Körperwasser, Muskel- und Knochenmasse, BMI, Zeitpunkt der letzten Messung | `GET /body-measurements` | Muss |
| E7 | Aktivitäten | letzte Aktivität: Titel, Sportart, Beginn, Distanz, Bewegungszeit; markierte Fahrzeugfahrten zählen nicht | `GET /activities` | Muss |
| E8 | Aktivitäten | erledigte Aktivitäten als eigener Kalender | `GET /activities` | Später |
| E9 | Gesundheit | ältere Messungen als Langzeitstatistik übernehmen | `GET /body-measurements` | Später |

Regeln dazu:

- **Fehlende Werte sind unbekannt, nie 0.** Eine Woche ohne Training ist dagegen wirklich 0.
- Jeder Gesundheitswert stammt aus der letzten Messung, die ihn enthält.
- Einheiten metrisch wie in der API; die Umrechnung überlässt die Integration Home Assistant (`device_class`).
- „Heute“ kommt aus der Antwort von TrackCraft (`today`), nicht aus der Uhr von Home Assistant.
- Die Kennungen der Entitäten sind dauerhaft stabil; alle hängen an einem Gerät „TrackCraft“.

## 4. Gesundheitswerte

Gesundheitswerte sind besonders schützenswert. Deshalb:

- Sie erscheinen nur, wenn der Bereich Gesundheit im Zugang freigegeben ist. Das ist die bewusste Entscheidung in
  TrackCraft; die Integration schaltet nichts von selbst frei.
- Die Dokumentation weist darauf hin, dass für Assist freigegebene Werte bei Cloud-Modellen an deren Anbieter gehen.
- In Diagnosedaten stehen keine Messwerte.

Durchschnittliche Herzfrequenz und Belastung einzelner Aktivitäten liefert TrackCraft nur mit dem Unterschalter
Herzfrequenz. Die erste Fassung braucht ihn nicht.

## 5. Betrieb

| Nr. | Anforderung | Stufe |
| :--- | :--- | :--- |
| B1 | Abfrage alle 15 Minuten, einstellbar ab 5 Minuten. Jede Quelle wird je Runde höchstens einmal abgefragt, nicht je Sensor. Zeigt jemand einen Kalenderzeitraum an, wird er zusätzlich frisch gelesen. | Muss |
| B2 | Ist TrackCraft nicht erreichbar, sind die Entitäten nicht verfügbar; das Protokoll bekommt dazu eine Meldung, keine je Runde. | Muss |
| B3 | Fällt eine Quelle aus oder ist ihr Bereich gesperrt, laufen die anderen weiter. | Muss |
| B4 | Aktion „Jetzt aktualisieren“ für Automationen, etwa nach dem Garmin-Abruf. | Später |
| B5 | Diagnosedaten zum Herunterladen, ohne Token, Titel, Notizen und Messwerte. | Muss |

## 6. Datenschutz und Sicherheit

- Die Integration liest nur. Der Schalter „Darf planen“ des Zugangs wird nicht gebraucht, und die Anleitung empfiehlt,
  ihn auszulassen.
- Das Token steht weder in Protokollen noch in Diagnosedaten, Fehlermeldungen oder Attributen.
- Keine Verbindungen außer zu TrackCraft, keine Nutzungsstatistik.
- Koordinaten und Strecken liefert die API an Zugänge ohnehin nicht.

## 7. Verteilung und Qualität

- Installation über HACS als eigenes Repository, Domain `trackcraft`, Code unter `custom_components/trackcraft/`.
  HACS braucht dafür ein **öffentliches** Repository mit Beschreibung, `hacs.json` und einem Symbol unter `brand/`.
- Keine zusätzlichen Python-Pakete; Home Assistant bringt alles Nötige mit.
- Oberfläche auf Deutsch und Englisch, Anleitung in beiden Sprachen.
- Automatische Tests für Einrichtung, alle Fehlerfälle aus V4, fehlende Bereiche und leere Daten; `hassfest` und die
  HACS-Prüfung in der CI.
- Testdaten sind erfunden. Keine echten Trainings- oder Gesundheitswerte, Hostnamen oder Token im Repository.
- Der API-Vertrag ist
  [`docs/api/openapi.yaml`](https://github.com/ulilaun/trackcraft/blob/main/docs/api/openapi.yaml) in TrackCraft.
  Braucht die Integration etwas Neues, wird es zuerst dort beschrieben und gebaut.

## 8. Voraussetzungen

- TrackCraft ab 1.5 (Zugänge mit Token, `GET /access`).
- Home Assistant ab 2026.3; erst damit gehen Symbole im eigenen Repository.

## 9. Entscheidungen

Entschieden am 27.12.2026:

| Nr. | Frage | Entscheidung |
| :--- | :--- | :--- |
| O1 | Wie kommt die CA in die Einrichtung? | steckt im Einrichtungscode; sonst Inhalt der `.crt` einfügen |
| O2 | Mindestversion von Home Assistant | 2026.3, wegen der Symbole |
| O3 | Kennzahlen je Sportart (E2) | Auswahl in den Optionen; abgewählte Sensoren werden entfernt |
| O4 | Bleiben erledigte Einheiten im Kalender? | ja, im Titel mit ✓ gekennzeichnet; ausgelassene fehlen. Der Kalenderzustand richtet sich nach offenen Einheiten |
| O5 | Termine im Kalender anlegen und verschieben? | erst nach der lesenden Fassung |
| O6 | Lizenz | AGPL-3.0-or-later wie TrackCraft |

## 10. Reihenfolge

1. Verbindung und Einrichtung (V1–V7), Statistik, Form und Diagnosedaten. **Gebaut.**
2. Plan mit Kalendern und Sensoren. **Gebaut.**
3. Gesundheit und letzte Aktivität. **Gebaut.**
4. Anleitung, HACS und erste Veröffentlichung.
