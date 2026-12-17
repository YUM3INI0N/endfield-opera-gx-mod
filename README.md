# Arknights: Endfield — Opera GX Mod (Official Edition)

**English.** Three fan-made Opera GX mods live in this repo. **Official Edition** (`mods/endfield-official`) is tactical yellow on the Talos-II daylight plate. **Wuling Edition** (`mods/endfield-wuling`) is turquoise on very dark green. **Laevatain Edition** (`mods/endfield-laevatain`) is crimson on almost-black red, with the flame wallpaper and a short loop of *Blurring*. Load any of those folders in Opera GX. You do not need to build anything. None of the packs is a Hypergryph or Opera product.

## Was du laden musst

Der fertige Mod liegt schon im Repository. Python, ffmpeg oder Node brauchst du nur, wenn du ihn später selbst neu bauen willst.

1. Öffne das Repository auf GitHub und lade es als ZIP herunter (**Code** → **Download ZIP**). Wer Git benutzt, klont es stattdessen.
2. Entpacke die ZIP-Datei. Merke dir den Ordner.
3. Öffne **Opera GX** (der normale Opera-Browser lädt GX-Mods nicht).
4. Gib in die Adresszeile `opera://extensions` ein und bestätige.
5. Schalte oben rechts **Entwicklermodus** ein.
6. Klicke **Entpackte Erweiterung laden**.
7. Wähle den Ordner des Mods, in dem `manifest.json` direkt liegt: `mods/endfield-official`, `mods/endfield-wuling` oder `mods/endfield-laevatain`.
8. Der Mod erscheint in der Liste. Öffne danach `opera://mods` oder das Mods-Panel in der GX-Seitenleiste und wähle ihn bei den Bereichen aus, die du nutzen willst. Das Laden allein schaltet Musik und Wallpaper noch nicht ein. Alle drei Mods können nebeneinander installiert sein. Im Panel suchst du dir pro Bereich aus, welches Pack gilt.

## Funktionen einzeln schalten

Im Mods-Panel suchst du dir pro Bereich aus, ob dieser Mod dafür zuständig ist. Du kannst also nur das Wallpaper nehmen und die Sounds auslassen, oder umgekehrt.

| Bereich | Was du hörst oder siehst |
| --- | --- |
| Theme | Dunkel: Tactical Yellow auf einem blauschwarzen Grund. Hell: dasselbe Gelb auf hellem Industrie-Grau. |
| Wallpaper | Dieselbe Tageslicht-Aufnahme der Talos-II-Anlage für Hell und Dunkel. |
| Hintergrundmusik | Das Site-Theme, als Schleife. Unter `opera://settings/background_music_settings` den Mod als Quelle wählen und die Musik einschalten. |
| Browser-Sounds | Die zwölf UI-Sounds der Site, leiser und weicher gemischt. |
| Tastatur-Sounds | Ein einzelner leiser Buchstabenklick, plus eigene leise Sounds für Leertaste, Enter und Rücktaste. |
| Shader | **Tactical HUD** (langsam wandernder Sweep) oder **Tactical Visor** (dasselbe, still, sparsamer für die GPU). Nur ein Shader ist gleichzeitig aktiv. |
| Web-Modding | Gelbe Markierungen auf Google, YouTube, GitHub, Discord und X, ohne das Layout der Seiten zu verschieben. |
| App-Icon | Das Endfield-Zeichen. Unter `opera://configure/mods/interface/app_icon` auswählen und Opera GX neu starten. |

Farben, Lautstärke und ob ein Shader läuft, stellst du danach ganz normal in Opera GX ein. Der Mod ersetzt diese Regler nicht.

## Wuling Edition

`mods/endfield-wuling` ist die zweite Fassung, Version 1.0.1, ebenfalls Schema 2.

| Bereich | Was du hörst oder siehst |
| --- | --- |
| Theme | Türkis auf sehr dunklem Grün. Dunkel `#45D9B8` auf `#091C14`, hell `#2A9D8A` auf `#D9E6E2`. |
| Wallpaper | Dieselbe neblige Schrein-Aufnahme für Hell und Dunkel. Speed-Dial-Text ist weiß `#FFFFFF` mit Waldschatten `#091C0E`. |
| Hintergrundmusik | *Peace Under a Vast Sky* von Metal Scar Radio & MeLo_綠蘿組, als kurze, schon geloopt Vorschau. |
| Sounds | Dieselben leisen Tastatur- und Browser-Sounds wie in der Official Edition v1.0.2. Buchstaben bleiben bei einer einzigen Datei, `keyboard/letter_1.wav`. |
| Shader und Web-Modding | Dieselbe ruhige HUD-Form, in Türkis `#45D9B8` auf sehr dunklem Grün `#091C14`. |
| App-Icon | Das Endfield-Zeichen, Türkis auf sehr dunklem Grün. |

Die Musikdatei `packs/wuling/music/peace_under_a_vast_sky.mp3` ist die kurze Vorschau. Die volle Fassung (3:31) legst du unter **demselben Dateinamen** in `packs/wuling/music/` ab und baust neu:

```bash
python3 tools/build_mod.py wuling
```

Danach lädst du `mods/endfield-wuling` erneut.

## Laevatain Edition

`mods/endfield-laevatain` ist die dritte Fassung, Version 1.0.0, ebenfalls Schema 2.

| Bereich | Was du hörst oder siehst |
| --- | --- |
| Theme | Crimson auf fast schwarzem Rot. Dunkel `#D62839` auf `#120709`, hell `#BC2332` auf `#F1E5E7`. |
| Wallpaper | Dieselbe Flammen-Aufnahme für Hell und Dunkel. Speed-Dial-Text ist weiß `#FFFFFF` mit Schatten `#120709`. |
| Hintergrundmusik | *Blurring*, Laevatains Character EP von Metal Scar Radio, Naylon und chengcheng, als kurze, schon geloopt Vorschau. |
| Sounds | Dieselben leisen Tastatur- und Browser-Sounds wie in der Official Edition v1.0.2. Buchstaben bleiben bei einer einzigen Datei, `keyboard/letter_1.wav`. |
| Shader und Web-Modding | Dieselbe ruhige HUD-Form, in Crimson `#D62839` auf `#120709`. |
| App-Icon | Das Endfield-Zeichen, Crimson auf fast schwarzem Rot. |

Die Musikdatei `packs/laevatain/music/blurring.mp3` ist die kurze Vorschau. Die volle Fassung (3:21) legst du unter **demselben Dateinamen** in `packs/laevatain/music/` ab und baust neu:

```bash
python3 tools/build_mod.py laevatain
```

Danach lädst du `mods/endfield-laevatain` erneut.

## Charakter-Packs

`shared/` ist die gemeinsame Basis: Palette, Theme-Grenzen, UI-Sounds, Shader und CSS. `packs/official/` ist die Official Edition. Ein neues Pack wird ein eigener Ordner daneben und ein eigener Mod unter `mods/`.

So kommt später zum Beispiel Last Rite dazu:

1. Lies `packs/_template/ANLEITUNG.md`.
2. Kopiere `packs/_template` nach `packs/last-rite`.
3. Lege Icon und Wallpapers hinein, setze in `pack.json` `"status": "ready"`, und ändere bei Bedarf nur den Farbton.
4. Baue mit `python3 tools/build_mod.py last-rite`.
5. Lade `mods/endfield-last-rite` genauso wie die Official Edition. Beide Mods können nebeneinander installiert sein. Im Mods-Panel wählst du pro Bereich, welches Pack gilt.

Sounds, Shader und CSS bleiben die der Basis, solange das Pack sie nicht ersetzt.

## Neu bauen

Das ist optional. `mods/endfield-official` und `mods/endfield-wuling` liegen schon fertig im Repository.

```bash
python3 -m pip install -r tools/requirements.txt
python3 tools/build_mod.py official
python3 tools/build_mod.py wuling
python3 tools/build_mod.py laevatain
```

Dafür müssen `ffmpeg` und `ffprobe` installiert sein. Das Skript schreibt den entpackten Mod und prüft danach:

- `manifest.json` ist gültiges JSON, Manifest v3, `schema_version` 2 (App-Icon, Musik, Sounds, Theme, Wallpaper, Shader und Web-Modding als benannte Listen)
- Theme-Farben sind ganze HSL-Zahlen in dem Bereich, den Opera GX lädt
- jede Datei, die das Manifest nennt, liegt am angegebenen Pfad
- Wallpaper sind JPG und mindestens 1600×900
- Icons sind PNG in 128, 256 und 512, das App-Icon ist 512
- Musik ist Joint-Stereo-MP3, etwa 145–180 kbps, um −16 LUFS
- UI-Sounds sind normalisiert, ohne langes Schweigen am Anfang
- Tastatur-Sounds sind kurze 16-bit-WAVs
- Shader sind SkSL (die GLSL-Variante, die Opera GX ausführt): erlaubte Uniforms, `main()`, Klammern, `iChunk.eval`

`python3 tools/build_mod.py --list` zeigt die Packs. `python3 tools/build_mod.py --validate mods/endfield-official`, `mods/endfield-wuling` und `mods/endfield-laevatain` prüfen einen schon gebauten Ordner noch einmal.

## Farben

Die Site-Palette aus dem Mockup:

| Name | Hex |
| --- | --- |
| Tactical Yellow | `#FFFA00` |
| Logo Yellow | `#FFFF21` |
| Lore | `#131419` |
| Obsidian | `#0F1015` |
| Charcoal | `#191919` |
| Panel | `#1F1F22` |
| Steel | `#35373C` |
| White | `#FFFFFF` |
| Silver | `#B2B2B2` |
| Signal Green | `#00FFA2` |
| Magenta | `#FF1AAC` |

Opera GX mischt Theme-Farben in HSL und sperrt die Helligkeit der Flächenfarbe. Der Akzent bleibt Tactical Yellow (`h` 59, `s` 100, `l` 50 im Dunkeln und `l` 48 im Hellen). Die dunkle Fläche sitzt bei `l` 16 mit einem leichten Blau, die helle bei `l` 91 als Industrie-Grau. Signal Green und Magenta bleiben Akzente in der Palette, nicht die Browserfarbe.

## Audio

Die UI-Sounds stammen von der öffentlichen Arknights: Endfield-Website von Gryphline / Hypergryph. *Peace Under a Vast Sky* ist von Metal Scar Radio & MeLo_綠蘿組. *Blurring* ist von Metal Scar Radio, Naylon und chengcheng. Alles liegt den Mods für den persönlichen Gebrauch bei. Bitte lade die Mods nicht in einen öffentlichen Store und gib die Töne nicht als eigene Arbeit weiter. Der Text steht in den `license.txt`-Dateien der drei Mods.

## Ordner

```text
shared/                 Basis für jedes Pack (Palette, Shader, CSS, Quelldateien)
packs/official/         Official Edition, inklusive der leisen UI-Sounds
packs/wuling/           Wuling Edition (Wallpaper, Musik, Türkis-Shader und CSS)
packs/laevatain/        Laevatain Edition (Wallpaper, Musik, Crimson-Shader und CSS)
packs/_template/        Vorlage und Anleitung für Last Rite, …
tools/build_mod.py      Bauen und Prüfen
mods/endfield-official/ Fertige Official Edition
mods/endfield-wuling/   Fertige Wuling Edition
mods/endfield-laevatain/ Fertige Laevatain Edition
```
