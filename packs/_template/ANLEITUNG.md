# Charakter-Pack anlegen

Jedes Pack ist ein eigener Opera-GX-Mod. Die gemeinsame Basis (Farben, Sounds, Shader, CSS) liegt in `shared/`. Ein Charakter-Pack ersetzt nur, was sich ändern soll: Icon, Wallpaper, optional die Akzentfarbe und optional die Musik.

Beispiele, die später so ergänzt werden können: **Last Rite**, **Laevatain**.

## 1. Ordner kopieren

Kopiere `packs/_template` nach `packs/last-rite` (Kleinbuchstaben, Bindestriche).

Öffne `packs/last-rite/pack.json` und setze:

- `"status": "ready"` (sonst baut das Skript das Pack nicht)
- `"id": "last-rite"`
- `"name"`, `"description"`, `"output": "mods/endfield-last-rite"`
- `"app_icon"."id"` und `"name"`

## 2. Eigene Dateien

Lege in den Pack-Ordner:

| Datei | Was |
| --- | --- |
| `icon.png` | Quadratisches Icon, am besten 512×512. Das Skript leitet die Opera-Größen ab. |
| `wallpaper_dark.jpg` | Dunkles Wallpaper, mindestens 1920×1080, JPG. |
| `wallpaper_light.jpg` | Helles Wallpaper, mindestens 1920×1080, JPG. `"light": "derive"` geht auch: dann wird das helle Bild aus dem dunklen erzeugt, wie bei der Official Edition. |

Passe die Pfade in `pack.json` an diese Dateien an.

`"music": null` übernimmt die Official-Edition-Musik. Für ein eigenes Stück setze einen Pfad auf eine MP3. Das Skript normalisiert und schleift sie.

## 3. Akzentfarbe

`theme_overrides` ändert nur die Felder, die du setzt. Official Edition bleibt bei Tactical Yellow (`h` 59). Für einen Charakter reicht oft ein anderer Farbton:

```json
"theme_overrides": {
  "dark": { "gx_accent": { "h": 330 } },
  "light": { "gx_accent": { "h": 330 } }
}
```

Opera GX nimmt nur ganze Zahlen. Hue 0–360, Sättigung 0–100. Die Helligkeit des Akzents muss zwischen 30 und 80 bleiben. Die Sekundärfarbe ist fest: dunkel `l` 16, hell `l` 88–91. Steht ein Wert daneben, bricht das Bau-Skript ab, bevor Opera GX den Mod ablehnt.

Lass `shaders` und die Sounds weg, wenn der Charakter die gemeinsame Endfield-Basis behalten soll. `"inherits"` steuert genau das.

Das Bau-Skript schreibt `schema_version` 2. Opera GX verlangt diese Version, sobald ein Mod ein App-Icon hat, und erwartet dann Listen mit `id` und `name` für Musik, Sounds, Theme, Wallpaper, Shader und Web-Modding (`page_styles`). Die `manifest.json` im Ausgabeordner nicht von Hand auf Schema 1 zurücksetzen.

## 4. Bauen und laden

Aus dem Repository-Stamm:

```bash
python3 -m pip install -r tools/requirements.txt
python3 tools/build_mod.py last-rite
```

Der fertige Ordner liegt unter `mods/endfield-last-rite`. Laden in Opera GX geht wie bei der Official Edition: `opera://extensions` → Entwicklermodus → Entpackte Erweiterung laden → diesen Ordner wählen.

Mehrere Mods können nebeneinander installiert sein. Im Mods-Panel suchst du dir pro Bereich (Wallpaper, Musik, Sounds) aus, welches Pack aktiv ist.
