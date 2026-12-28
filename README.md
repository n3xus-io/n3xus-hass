# n3xus für Home Assistant

Das n3xus-Design als Theme für [Home Assistant](https://www.home-assistant.io/), hell und dunkel.

## Installation

Voraussetzung ist Home Assistant 2026.12 oder neuer. In der `configuration.yaml` muss der Ordner für Themes eingebunden sein:

```yaml
frontend:
  themes: !include_dir_merge_named themes
```

Nach einer Änderung an dieser Stelle Home Assistant neu starten.

1. Im Marketplace dieses Repository als eigenes Repository hinzufügen: `https://github.com/n3xus-io/n3xus-hass`, Typ **Theme**.
2. «n3xus Theme» öffnen und herunterladen.
3. Im eigenen Benutzerprofil das Theme **n3xus** auswählen.

## Aufbau

| Pfad | Inhalt |
|---|---|
| `themes/` | Das Theme, direkt in diesem Ordner |
| `hacs.json` | Angaben für den Marketplace |
| `.github/workflows/validate.yaml` | Prüfung der Marketplace-Vorgaben |

Der Marketplace nimmt pro Repository nur einen Typ auf. Integrationen, Dashboard-Karten und Templates brauchen deshalb je ein eigenes Repository.

## Mitarbeit

Dieses Repository ist öffentlich. Zugangsdaten, interne Adressen, Hostnamen, Entitäten und Screenshots aus echten Installationen gehören nicht hinein.
