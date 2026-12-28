# n3xus für Home Assistant

Eine Integration für alles, was es von und für n3xus in [Home Assistant](https://www.home-assistant.io/) gibt. Sie besteht aus Teilen, die du einzeln einschaltest:

| Teil | Was er bringt |
|---|---|
| Theme | Das n3xus-Design, hell und dunkel |
| Home Insights | Kennzahlen, Rückblicke in ganzen Sätzen und ein Dashboard zum Alltag zuhause |

![Dashboard im hellen Modus](images/hell.png)

![Dashboard im dunklen Modus](images/dunkel.png)

## Installation

Voraussetzung ist Home Assistant 2026.12 oder neuer.

1. Im Marketplace `https://github.com/n3xus-io/n3xus-hass` als eigenes Repository hinzufügen, Typ **Integration**, und «n3xus» herunterladen.
2. Home Assistant neu starten, falls es dazu auffordert.
3. Unter **Einstellungen > Geräte & Dienste > Integration hinzufügen** «n3xus» wählen und dann den Teil. Für jeden weiteren Teil diesen Schritt wiederholen.

## Teile ein- und ausschalten

Jeder Teil ist ein eigener Eintrag unter **Geräte & Dienste > n3xus**. Über das Menü des Eintrags lässt er sich deaktivieren, wieder aktivieren oder löschen, ohne die anderen Teile zu berühren. Updates kommen für alle Teile gemeinsam.

### Theme

Das Theme liegt danach unter `themes/n3xus/` im Konfigurationsordner. Damit Home Assistant es lädt, muss der Ordner in der `configuration.yaml` eingebunden sein:

```yaml
frontend:
  themes: !include_dir_merge_named themes
```

Fehlt das, erscheint ein Hinweis unter **Einstellungen > Reparaturen**. Ausgewählt wird das Theme **n3xus** im eigenen Benutzerprofil. Beim Deaktivieren oder Löschen des Teils wird die Datei wieder entfernt. Lösche darum den Eintrag, bevor du die Integration im Marketplace entfernst.

### Home Insights

Home Insights wertet den Verlauf im Recorder lokal aus: Aufstehen und Bettzeit, Zeit zuhause, Orte, Gerätenutzung, Licht, Türen, Schlaf und Schritte. Daraus entstehen Sensoren, ein kurzer Rückblick pro Person und das Dashboard **Insights** in der Seitenleiste. Die Bilder zeigen erfundene Daten.

![Übersicht von Home Insights](images/home-insights-zuhause.jpg)

Einrichtung, alle Kennzahlen und die Karten stehen in [`docs/home-insights.md`](docs/home-insights.md).

## Entwicklung

Ein Teil ist ein Unterordner von `custom_components/n3xus/`. Was er mitbringen muss, steht in [`parts.py`](custom_components/n3xus/parts.py), dort wird er auch eingetragen. Dazu kommen seine Texte in `translations/`. Eine neue Version braucht die erhöhte `version` in der `manifest.json` und ein Release auf GitHub.

Die Tests starten ein echtes Home Assistant und brauchen Python 3.14:

```sh
python -m venv .venv
.venv/bin/pip install -r tests/requirements.txt
.venv/bin/python -m pytest
```

Dieses Repository ist öffentlich. Zugangsdaten, interne Adressen, Hostnamen, Entitäten und Screenshots aus echten Installationen gehören nicht hinein.
