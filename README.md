# Arknights: Endfield — Opera GX Mod (Official Edition)

**English.** This is a fan-made Opera GX mod of the official Arknights: Endfield site: tactical yellow on obsidian, a dark and a light Talos-II wallpaper, the site theme, the twelve UI sounds, and a quiet HUD shader. Download the repository and load `mods/endfield-official` in Opera GX. You do not need to build anything. "Official Edition" means this pack follows the public site. It is not a Hypergryph or Opera product. Later character packs (Last Rite, Laevatain, and others) plug into `packs/` beside this one.

## Was du laden musst

Der fertige Mod liegt schon im Repository. Python, ffmpeg oder Node brauchst du nur, wenn du ihn später selbst neu bauen willst.

1. Öffne das Repository auf GitHub und lade es als ZIP herunter (**Code** → **Download ZIP**). Wer Git benutzt, klont es stattdessen.
2. Entpacke die ZIP-Datei. Merke dir den Ordner.
3. Öffne **Opera GX** (der normale Opera-Browser lädt GX-Mods nicht).
4. Gib in die Adresszeile `opera://extensions` ein und bestätige.
5. Schalte oben rechts **Entwicklermodus** ein.
6. Klicke **Entpackte Erweiterung laden**.
7. Wähle den Ordner `mods/endfield-official`. In diesem Ordner liegt `manifest.json` direkt, nicht eine Ebene darüber.
8. Der Mod erscheint in der Liste. Öffne danach `opera://mods` oder das Mods-Panel in der GX-Seitenleiste und wähle ihn bei den Bereichen aus, die du nutzen willst. Das Laden allein schaltet Musik und Wallpaper noch nicht ein.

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

## Charakter-Packs

`shared/` ist die gemeinsame Basis: Palette, Theme-Grenzen, UI-Sounds, Shader und CSS. `packs/official/` ist die Official Edition. Ein neues Pack wird ein eigener Ordner daneben und ein eigener Mod unter `mods/`.

So kommt später zum Beispiel Last Rite oder Laevatain dazu:

1. Lies `packs/_template/ANLEITUNG.md`.
2. Kopiere `packs/_template` nach `packs/last-rite`.
3. Lege Icon und Wallpapers hinein, setze in `pack.json` `"status": "ready"`, und ändere bei Bedarf nur den Farbton.
4. Baue mit `python3 tools/build_mod.py last-rite`.
5. Lade `mods/endfield-last-rite` genauso wie die Official Edition. Beide Mods können nebeneinander installiert sein. Im Mods-Panel wählst du pro Bereich, welches Pack gilt.

Sounds, Shader und CSS bleiben die der Basis, solange das Pack sie nicht ersetzt.

## Neu bauen

Das ist optional. Der Ordner `mods/endfield-official` ist bereits das Ergebnis.

```bash
python3 -m pip install -r tools/requirements.txt
python3 tools/build_mod.py official
```

Dafür müssen `ffmpeg` und `ffprobe` installiert sein. Das Skript schreibt den entpackten Mod und prüft danach:

- `manifest.json` ist gültiges JSON, Manifest v3, `schema_version` 2 (App-Icon, Musik, Sounds, Theme, Wallpaper, Shader und Web-Modding als benannte Listen)
- Theme-Farben sind ganze HSL-Zahlen in dem Bereich, den Opera GX lädt
- jede Datei, die das Manifest nennt, liegt am angegebenen Pfad
- Wallpaper sind JPG und mindestens 1920×1080
- Icons sind PNG in 128, 256 und 512, das App-Icon ist 512
- Musik ist Joint-Stereo-MP3, etwa 145–180 kbps, um −16 LUFS
- UI-Sounds sind normalisiert, ohne langes Schweigen am Anfang
- Tastatur-Sounds sind kurze 16-bit-WAVs
- Shader sind SkSL (die GLSL-Variante, die Opera GX ausführt): erlaubte Uniforms, `main()`, Klammern, `iChunk.eval`

`python3 tools/build_mod.py --list` zeigt die Packs. `python3 tools/build_mod.py --validate mods/endfield-official` prüft einen schon gebauten Ordner noch einmal.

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

Musik und UI-Sounds stammen von der öffentlichen Arknights: Endfield-Website von Gryphline / Hypergryph. Sie liegen diesem Mod für den persönlichen Gebrauch bei. Bitte lade den Mod nicht in einen öffentlichen Store und gib die Töne nicht als eigene Arbeit weiter. Der genaue Text steht in `mods/endfield-official/license.txt`.

## Ordner

```text
shared/                 Basis für jedes Pack (Palette, Sounds, Shader, CSS, Quelldateien)
packs/official/         Official Edition
packs/_template/        Vorlage und Anleitung für Last Rite, Laevatain, …
tools/build_mod.py      Bauen und Prüfen
mods/endfield-official/ Fertiger Mod zum Laden
```
