# Home Insights

Dieser Teil von n3xus berechnet aus dem Recorder-Verlauf laufend Kennzahlen über euer Leben zuhause. Dazu gehören Aufstehzeit, Bettzeit, Zeit zuhause, Wege und Orte, die Nutzung von Geräten, Lichtstunden, Türöffnungen, Trends bei Schlaf und Schritten und Auffälligkeiten. Jede Kennzahl ist ein normaler Sensor. Du kannst sie in Dashboards, Automationen und Statistiken verwenden.

Alles läuft lokal. Home Insights liest nur den Recorder und schreibt nichts an Geräte.

![Übersicht mit erfundenen Daten](../images/home-insights-zuhause.jpg)

![Seite einer Person mit erfundenen Daten](../images/home-insights-person.jpg)

## Einrichtung

Füge unter **Einstellungen > Geräte & Dienste > Integration hinzufügen** «n3xus» hinzu und wähle **Home Insights**. Voraussetzung ist der Recorder, der mit `default_config:` immer läuft.

Der Dialog hat fünf Seiten. Alle Felder sind optional, und du kannst sie später unter **Konfigurieren** ändern.

| Seite | Feld | Wofür |
|---|---|---|
| Personen und Haus | Personen | Zeit zuhause, Aufbruch, Heimkehr, Orte, Pendelweg, «Wohnung leer» |
| | Bewegungsmelder | erste und letzte Aktivität, Nachtruhe, Tages- und Wochenprofil |
| | Türkontakte | Türöffnungen, lange offene Türen |
| | Schlösser | Zeit unverriegelt, unverriegelt bei leerer Wohnung |
| Licht | Lichter | Lichtstunden, Licht bei leerer Wohnung |
| | Licht für die Bettzeit | letztes Ausschalten am Abend gilt als Bettzeit |
| Geräte und Ereignisse | Genutzte Geräte | TV, Lautsprecher, Saugroboter, Ventilator, Stehtisch, Zahnbürste, Alarmanlage … |
| | Ereignisse | Tasten, Szenen, Skripte: wie oft ausgelöst |
| Messwerte und Zähler | Messwerte (Tagesmittel) | Temperatur, Luftfeuchtigkeit |
| | Tageswerte (letzter Wert) | Schritte, Schlafdauer, Schlafscore, Ruhepuls, Gewicht |
| | Zähler | Kilometerstand, Energie, E-Bike-Distanz |
| Auswertung | Zeitraum, Tagesbeginn, Aktualisierung | Standard: 30 Tage, 4 Uhr, alle 30 Minuten |

**Wichtig:** Der Zeitraum kann nicht länger sein als das, was dein Recorder speichert (`purge_keep_days`). Ist eine gewählte Quelle vom Recorder ausgeschlossen, meldet das der Sensor **Quellen ohne Aufzeichnung**.

### Geräte den Personen zuordnen

Nach den Einstellungen folgt der Schritt **Geräte zuordnen**. Wähle eine Person und dann ihre Geräte, zum Beispiel die Garmin-Uhr, die Waage, die Zahnbürste oder den Stehtisch, oder einzelne Entitäten. Danach kommst du zurück zur Übersicht und kannst die nächste Person zuordnen. Lässt du das Feld leer, wird gespeichert. Du kannst die Zuordnung jederzeit unter **Konfigurieren** ändern.

Was eine Zuordnung bewirkt:

- **Alle Entitäten eines Geräts gehören der Person.** Ihre Werte erscheinen in ihrem Rückblick und in ihrer Ansicht, nicht beim Haushalt. Das funktioniert auch bei Geräten, deren Namen keinen Personennamen enthalten, wie «Garmin Connect» oder «Standing Desk».
- **Werte werden automatisch erkannt** (abschaltbar): Aus einem Gerät wertet die Integration Schritte, Schlafdauer, Schlafscore, Ruhepuls, Stress, Body Battery, HRV, Gewicht, Sauerstoffsättigung, Intensitätsminuten, aktive Zeit und Stockwerke aus. Gerätehauptentitäten wie ein Stehtisch, Ventilator oder Mediaplayer zählen als Nutzung. Werte vom Vortag, Wochenwerte, Ziele, Empfehlungen («optimale Bettzeit») und Rekorde lässt sie weg. Von einer Garmin-Uhr mit über 100 Sensoren bleiben so rund ein Dutzend.
- **Schlafzeiten:** Liefert das Gerät eine Einschlaf- und eine Aufwachzeit, bekommt die Person echte Schlafdaten statt einer Schätzung aus dem Licht. Dazu gehören typisches Einschlafen und Aufwachen (vor Werktagen und freien Tagen), Schlafdauer Ø 7 Nächte und Ø Zeitraum, letzte Nacht, die Schwankung der Einschlafzeit, ein Schlafdiagramm pro Nacht und ein eigener Absatz im Text: «Laut deiner Uhr schläfst du meistens von 23:00 bis 06:45 …».
- **Einzeln gewählte Entitäten** werden immer ausgewertet: Zahlen als Tageswert, alles andere als Nutzung.

Ohne Zuordnung gilt weiterhin: Kommt der Vorname einer Person im Namen vor (z. B. «Jonas Zahnbürste»), gehört das Gerät ihr.

### Beispiel für eine Auswahl

- Personen: `person.jonas`, `person.anna`
- Bewegungsmelder: `binary_sensor.flur_bewegung`
- Türkontakte: `binary_sensor.haustuer`
- Schlösser: `lock.haustuer`
- Lichter: einzelne Lampen statt Gruppen, z. B. `light.wohnzimmer`, `light.kueche`. Lichtgruppen melden oft «an», solange irgendeine Lampe darin brennt, und erhöhen so die Lichtstunden.
- Licht für die Bettzeit: das Licht, das abends zuletzt ausgeht, z. B. `light.wohnzimmer`
- Genutzte Geräte: `media_player.wohnzimmer_tv`, `vacuum.staubsauger`
- Ereignisse: `event.wandtaster`, `scene.filmabend`
- Messwerte: `sensor.wohnzimmer_temperatur`
- Tageswerte: leer lassen und die Uhr oder Waage der Person zuordnen
- Zähler: `sensor.auto_kilometerstand`

## Was berechnet wird

Die Sensoren sind nach Geräten gruppiert: *Haushalt*, *Person …*, *Licht*, *Nutzung …*, *Ereignisse*, *Messwerte*, *Tageswerte*, *Zähler*.

**Pro Person**
Zuhause heute, Ø 7 Tage und Ø Zeitraum (mit werktags/Wochenende), Zuhause-Anteil, Abwesenheiten heute und pro Tag, erster Aufbruch und letzte Heimkehr heute, typischer Aufbruch und typische Heimkehr werktags, längste Abwesenheit, Tage ganz zuhause, Tage in Folge aus dem Haus, häufigster Ort (mit Stunden und Besuchen pro Ort), Anzahl verschiedener Orte, Zeit unterwegs ohne Zone, Weg bis zum ersten Ort am Morgen.

**Haushalt**
Wohnung leer heute und Ø, alle zuhause heute und Ø, typisch leere Stunde, Bewegungen heute und Ø, erste Aktivität heute, typischer Start werktags und am Wochenende, Frühaufsteher-Tage, letzte Aktivität am Abend, Nachteulen-Tage, nächtliche Bewegungen, ruhige Nächte, aktivste Stunde, aktivster und ruhigster Wochentag, Bettzeit gestern und typisch (vor Arbeitstagen und freien Tagen), Schwankung der Bettzeit, Nachtruhe Ø, Wachfenster Ø, Türöffnungen heute und Ø, lange offene Türen, Zeit unverriegelt, unverriegelt bei leerer Wohnung, Abschliessen pro Tag.

**Licht**
Lichtstunden heute und Ø, Profil pro Stunde, meistgenutztes Licht, Licht bei leerer Wohnung (heute und im Zeitraum), vergessenes Licht.

**Pro Gerät**
Nutzung heute (mit «läuft gerade» und «zuletzt»), Ø pro Tag, Tage genutzt, Sitzungen pro Tag mit typischer Dauer, übliche Startzeit, meistgenutzte Stunde, längste Sitzung.

**Ereignisse**
Pro Taste, Szene oder Skript: Ø pro Tag, heute, gesamt, zuletzt, häufigste Stunde. Dazu die Summe aller Ereignisse.

**Messwerte, Tageswerte, Zähler**
Ø 7 Tage, Ø Zeitraum, Trend zur Vorwoche in %, höchster und tiefster Tag. Bei Zählern: Zuwachs heute, diese Woche, Ø pro Tag, Rekordtag.

**Zusammenfassung und Auffälligkeiten**
- `sensor.haushalt_zusammenfassung` enthält in den Attributen eine Tabelle mit einer Zeile pro Tag, die Rekorde (z. B. «Am frühesten ging es am Samstag, 14. März los, schon um 05:20.») und die Auffälligkeiten. Diese grossen Attribute werden nicht im Recorder gespeichert.
- `binary_sensor.haushalt_ungewohnlicher_tag_gestern` ist an, wenn der gestrige Tag in einer Kennzahl um mehr als zwei Standardabweichungen vom Üblichen abwich. Dafür braucht es mindestens 7 Vergleichstage. Das Attribut `hinweise` sagt, was auffiel, z. B. «Lichtstunden: 12 h (sonst Ø 5 h)».

Dienst `n3xus.insights_refresh` lädt alles sofort neu.

## So wird gerechnet

- **Nutzung:** Jeder Zustand ausser `off`, `idle`, `standby`, `paused`, `docked`, `closed`, `locked`, `disarmed` und `unavailable` zählt als Nutzung. Pausen unter 2 Minuten zählen zur selben Sitzung, Sitzungen unter 1 Minute zählen nicht.
- **Abwesenheit:** Eine Rückkehr unter 10 Minuten wird überbrückt, Abwesenheiten unter 20 Minuten zählen nicht.
- **Erste Aktivität:** erste Bewegung zwischen Tagesbeginn (Standard 4 Uhr) und 14 Uhr.
- **Letzte Aktivität:** letzte Bewegung zwischen 18 Uhr und dem Tagesbeginn des Folgetags.
- **Durchschnitte:** Sie zählen nur abgeschlossene Tage, an denen schon Daten aufgezeichnet waren. Der heutige Tag zählt nicht mit.
- **Messwerte:** Tagesmittel, zeitgewichtet. Sie werden einmal pro Tag geladen, weil sie viele Einträge haben.
- **Tageswerte:** jeweils der letzte Wert des Tages.

## Persönliches Dashboard

Nach der Einrichtung erscheint in der Seitenleiste **Insights**. Das Dashboard baut sich selbst aus den Sensoren auf und passt sich an, wenn du Quellen hinzufügst oder entfernst. Du kannst es unter **Konfigurieren → Auswertung → Dashboard in der Seitenleiste** ausschalten.

Jede Seite beginnt mit einem grossen Begrüssungsbereich, dessen Farbverlauf der Tageszeit folgt: warm am Morgen, blau tagsüber, violett am Abend, dunkel in der Nacht. Darin steht der persönliche Rückblick als fliessender Text, wichtige Werte sind hervorgehoben, und rechts stehen drei Kennzahlen auf Glas-Kacheln. Darunter folgen grosse Kennzahlen mit einem Mini-Verlauf der letzten 14 Tage und dem Vergleich zum Durchschnitt, danach die Diagramme mit Farbverläufen, Durchschnittslinie, hervorgehobenem Tag und Tooltips beim Darüberfahren. Wer in den Systemeinstellungen weniger Bewegung eingestellt hat, sieht die Diagramme ohne Animation.

| Ansicht | Inhalt |
|---|---|
| **Zuhause** | Rückblick für den Haushalt, Start, Bettzeit, Nachtruhe, leere Wohnung, Bewegungen, Wachfenster pro Tag, euer Tag nach Uhrzeit, Bemerkenswertes, Heatmap Wochentag × Uhrzeit, Zeit zuhause pro Person, leere Wohnung |
| **Eine Seite pro Person** | «Guten Abend, Jonas» mit persönlichem Rückblick, Kennzahlen, Zeit zuhause pro Tag, die eigenen Orte als Rangliste, eigene Geräte und Werte |
| **Geräte** | pro Gerät heute, übliche Startzeit, längste Sitzung, Verlauf und Nutzung nach Uhrzeit |
| **Werte** | pro Messwert, Tageswert und Zähler: Ø 7 Tage, Ø Zeitraum, Trend, Verlauf |
| **Haus** | Licht, Tür und Schloss, Tasten und Szenen |
| **Tagebuch** | jeder Tag als Zeile mit allen Tageswerten |

Geräte und Werte erscheinen bei einer Person, wenn ihr Vorname im Namen vorkommt, zum Beispiel «**Jonas** Zahnbürste» oder «**Annas** Garmin Schritte».

### Die Texte

Für jede Person gibt es den Sensor **Persönlicher Rückblick** und für den Haushalt den Sensor **Rückblick**. Der Text ist ein kurzer Brief in vier Absätzen, ohne Aufzählungen:

> Heute bist du um 07:15 aus dem Haus und um 17:45 wieder heimgekommen. Insgesamt warst du heute zweimal weg und gut 13 Stunden zuhause.
>
> An Werktagen brichst du meistens gegen 07:30 auf und bist um 17:30 wieder da; bis zum ersten Ziel brauchst du in der Regel 20 Minuten. In den letzten sieben Tagen warst du im Mittel gut 15 Stunden am Tag zuhause, 30 Minuten mehr als im längeren Schnitt …

Jeder Satz erscheint nur, wenn die Daten dafür da sind. Der Zustand des Sensors ist eine kurze Überschrift wie «Wieder zuhause» oder «Gestern war etwas anders», der ganze Text steht im Attribut `text`. Du kannst ihn überall verwenden, etwa in einer Benachrichtigung am Abend:

```yaml
action: notify.mobile_app_mein_handy
data:
  title: "{{ states('sensor.person_jonas_personlicher_ruckblick') }}"
  message: "{{ state_attr('sensor.person_jonas_personlicher_ruckblick', 'text') | replace('**', '') }}"
```

### Eigenes Dashboard daraus machen

Das Insights-Dashboard ist schreibgeschützt, damit es immer aktuell bleibt. Wenn du es anpassen möchtest:

1. Lege unter **Einstellungen → Dashboards** ein neues Dashboard an.
2. Wähle oben rechts **⋮ → Raw-Konfigurationseditor** und füge ein:
   ```yaml
   strategy:
     type: custom:home-insights
   ```
3. Mit **⋮ → Kontrolle übernehmen** wird daraus ein normales Dashboard, das du frei bearbeiten kannst.

### Die Karte einzeln verwenden

`custom:home-insights-card` lässt sich in jedes Dashboard einbauen. Beispiele:

```yaml
type: custom:home-insights-card
chart: story
entity: sensor.person_jonas_personlicher_ruckblick
highlights:
  - entity: sensor.person_jonas_zuhause_o_7_tage
    name: Zuhause, Ø 7 Tage
```

```yaml
type: custom:home-insights-card
chart: stats
items:
  - entity: sensor.haushalt_typischer_start_werktags
    name: Start werktags
    column: Erste Aktivität          # Mini-Verlauf aus der Tagestabelle
  - entity: sensor.person_jonas_zuhause_heute
    name: Heute zuhause
    column: Jonas zuhause h
    compare: sensor.person_jonas_zuhause_o_30_tage   # zeigt Ø und Abweichung
```

```yaml
type: custom:home-insights-card
chart: daily
title: Zeit zuhause
columns: ["Jonas zuhause h", "Anna zuhause h"]
unit: h
days: 30
```

| chart | zeigt | wichtige Optionen |
|---|---|---|
| `story` | Begrüssung mit persönlichem Text | `entity`, `name`, `highlights` |
| `stats` | grosse Kennzahlen mit Mini-Verlauf | `items` mit `entity`, `name`, `column`, `compare`, `color` |
| `daily` | Tagesverlauf, Balken oder Linie mit Fläche | `columns`, `unit`, `days`, `style: line`, `color` |
| `hours` | 24-Stunden-Profil mit Spitze | `entity`, `attribute` (z. B. `pro_stunde_summe_h`) |
| `heatmap` | Wochentag × Uhrzeit | `entity: sensor.haushalt_aktivste_stunde` |
| `window` | Wachfenster pro Tag | `days` |
| `sleep` | Schlaf pro Nacht laut Uhr | `person` (Name wie in der Personenansicht), `days` |
| `bars` | Rangliste | `entity`, `attribute` (z. B. `stunden_pro_ort`, `stunden_pro_licht`) |
| `records` | Rekorde und Auffälliges als Text | – |
| `table` | Tagebuch | `columns`, `height` |

Alle Karten haben die Optionen `title` und `subtitle`. Welche Spalten es gibt, steht im Attribut `tage` von `sensor.haushalt_zusammenfassung`.

## Beispiel mit Standardkarten

```yaml
type: sections
title: Insights
sections:
  - type: grid
    cards:
      - type: heading
        heading: Tagesrhythmus
      - type: tile
        entity: sensor.haushalt_typischer_start_werktags
      - type: tile
        entity: sensor.haushalt_typische_bettzeit
      - type: tile
        entity: sensor.haushalt_nachtruhe_o_bettzeit_bis_start
      - type: tile
        entity: sensor.haushalt_wohnung_leer_heute
      - type: tile
        entity: binary_sensor.haushalt_ungewohnlicher_tag_gestern
  - type: grid
    cards:
      - type: heading
        heading: Jonas
      - type: tile
        entity: sensor.person_jonas_zuhause_heute
      - type: tile
        entity: sensor.person_jonas_typischer_aufbruch_werktags
      - type: tile
        entity: sensor.person_jonas_haufigster_ort
  - type: grid
    cards:
      - type: heading
        heading: Anna
      - type: tile
        entity: sensor.person_anna_zuhause_heute
      - type: tile
        entity: sensor.person_anna_typischer_aufbruch_werktags
      - type: tile
        entity: sensor.person_anna_haufigster_ort
  - type: grid
    cards:
      - type: heading
        heading: Verlauf
      - type: statistics-graph
        entities:
          - sensor.person_jonas_zuhause_heute
          - sensor.person_anna_zuhause_heute
          - sensor.haushalt_wohnung_leer_heute
        stat_types: [max]
        period: day
        days_to_show: 30
        chart_type: bar
```

Die genauen Entitäts-IDs findest du unter **Einstellungen → Geräte & Dienste → n3xus**.

## Datenschutz

Die Sensoren enthalten Aufenthaltsorte und Tagesabläufe. Jeder Benutzer dieses Home Assistant sieht das Dashboard und die Sensoren. Teile Screenshots davon nur mit erfundenen Daten.

## Entwicklung

`analysis.py` und `stories.py` hängen nicht von Home Assistant ab und lassen sich auch einzeln testen. `tests/test_insights.py` schreibt zehn erfundene Tage in einen echten Recorder und prüft Einrichtung, Kennzahlen, Texte, Dashboard, Dienst und Zuordnung.
