#!/usr/bin/env python3
"""Build and validate an Arknights: Endfield Opera GX mod pack.

The Official Edition is ready to load from mods/endfield-official after a
normal run. Character packs under packs/ reuse shared/ and only replace the
files named in their pack.json.

Usage:
  python3 tools/build_mod.py official
  python3 tools/build_mod.py --list
  python3 tools/build_mod.py --validate mods/endfield-official
  python3 tools/build_mod.py --self-test
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

REPO = Path(__file__).resolve().parents[1]
SR = 48000
PEAK_DB = -5.0

# Opera GX loads integer HSL. Accent lightness is rejected outside the band
# used by the official template and mods that actually install (about 39-72).
# Secondary lightness is locked by the GX color picker: 16 in dark mode,
# and 88-91 in light mode.
ACCENT_L = (30, 80)
# Dark secondary lightness is 16 on the Official Edition, 7 on Wuling, and 5
# on Laevatain (#120709). Light secondary reaches 92 on Laevatain (#F1E5E7).
SECONDARY_L = {"dark": (5, 16), "light": (88, 92)}
HUE = (0, 360)
SAT = (0, 100)

BROWSER_SLOTS = (
    "CLICK",
    "FEATURE_SWITCH_OFF",
    "FEATURE_SWITCH_ON",
    "HOVER",
    "HOVER_UP",
    "IMPORTANT_CLICK",
    "LEVEL_UPGRADE",
    "LIMITER_OFF",
    "LIMITER_ON",
    "SWITCH_TOGGLE",
    "TAB_CLOSE",
    "TAB_INSERT",
    "TAB_SLASH",
)
KEYBOARD_SLOTS = (
    "TYPING_BACKSPACE",
    "TYPING_ENTER",
    "TYPING_LETTER",
    "TYPING_SPACE",
)
ALLOWED_UNIFORMS = {
    "iChunk": {"shader"},
    "iChunkSize": {"float2", "vec2"},
    "iChunkOffset": {"float2", "vec2"},
    "iContentSize": {"float2", "vec2"},
    "iFrame": {"float"},
    "iTick": {"float"},
    "iDate": {"float4", "vec4"},
    "iRootViewColor": {"float4", "vec4"},
}


class BuildError(Exception):
    pass


def load_json(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise BuildError(f"{path} is not valid JSON: {exc}") from exc


def require_int(value, label: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise BuildError(f"{label} must be an integer, got {value!r}")
    return value


def check_channel(value, label: str, bounds: tuple[int, int]) -> int:
    number = require_int(value, label)
    low, high = bounds
    if not low <= number <= high:
        raise BuildError(f"{label} is {number}, outside {low}-{high}")
    return number


def check_theme(theme: dict) -> None:
    if set(theme) != {"dark", "light"}:
        raise BuildError("theme needs both dark and light")
    for mode, colors in theme.items():
        for role in ("gx_accent", "gx_secondary_base"):
            if role not in colors:
                raise BuildError(f"theme.{mode} is missing {role}")
            color = colors[role]
            for channel in ("h", "s", "l"):
                if channel not in color:
                    raise BuildError(f"theme.{mode}.{role} is missing {channel}")
            check_channel(color["h"], f"theme.{mode}.{role}.h", HUE)
            check_channel(color["s"], f"theme.{mode}.{role}.s", SAT)
            if role == "gx_accent":
                bounds = ACCENT_L
            else:
                bounds = SECONDARY_L[mode]
            check_channel(color["l"], f"theme.{mode}.{role}.l", bounds)


def merge_theme(base: dict, overrides: dict | None) -> dict:
    theme = json.loads(json.dumps(base))
    for mode, roles in (overrides or {}).items():
        if mode not in theme:
            raise BuildError(f"theme override has unknown mode {mode}")
        for role, channels in roles.items():
            if role not in theme[mode]:
                raise BuildError(f"theme override has unknown role {mode}.{role}")
            for channel, value in channels.items():
                if channel not in ("h", "s", "l"):
                    raise BuildError(f"unknown HSL channel {channel}")
                theme[mode][role][channel] = require_int(value, f"{mode}.{role}.{channel}")
    check_theme(theme)
    return theme


def run(cmd: list[str]) -> None:
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise BuildError(
            "command failed: "
            + " ".join(cmd[:6])
            + "\n"
            + (proc.stderr or proc.stdout or "").strip()
        )


def decode_audio(path: Path) -> np.ndarray:
    raw = subprocess.check_output(
        [
            "ffmpeg",
            "-v",
            "error",
            "-i",
            str(path),
            "-ac",
            "2",
            "-ar",
            str(SR),
            "-f",
            "f32le",
            "-",
        ],
        stderr=subprocess.STDOUT,
    )
    audio = np.frombuffer(raw, dtype=np.float32).copy()
    if audio.size < 2:
        raise BuildError(f"{path} decoded to silence")
    if audio.size % 2:
        audio = audio[:-1]
    return audio.reshape(-1, 2)


def write_wav(path: Path, audio: np.ndarray) -> None:
    if audio.ndim == 1:
        audio = audio[:, None]
    pcm = np.clip(audio, -1.0, 1.0)
    pcm = (pcm * 32767.0).astype("<i2")
    with wave.open(str(path), "wb") as handle:
        handle.setnchannels(pcm.shape[1])
        handle.setsampwidth(2)
        handle.setframerate(SR)
        handle.writeframes(pcm.tobytes())


def trim_silence(audio: np.ndarray, threshold_db: float, pad_end: float) -> np.ndarray:
    peak = np.max(np.abs(audio), axis=1)
    idx = np.flatnonzero(peak > 10 ** (threshold_db / 20.0))
    if idx.size == 0:
        raise BuildError("sound is silent after trimming")
    end = min(audio.shape[0], int(idx[-1] + 1 + pad_end * SR))
    return audio[int(idx[0]) : end]


def apply_fade(audio: np.ndarray) -> np.ndarray:
    audio = audio.copy()
    length = audio.shape[0]
    fade_in = min(int(0.0015 * SR), max(1, length // 8))
    fade_out = min(int(0.012 * SR), max(1, length // 4))
    if length < int(0.04 * SR):
        fade_in = min(fade_in, max(1, length // 10))
        fade_out = min(fade_out, max(1, length // 5))
    audio[:fade_in] *= np.linspace(0.0, 1.0, fade_in, dtype=np.float32)[:, None]
    audio[-fade_out:] *= np.linspace(1.0, 0.0, fade_out, dtype=np.float32)[:, None]
    return audio


def peak_normalize(audio: np.ndarray, target_db: float = PEAK_DB) -> np.ndarray:
    peak = float(np.max(np.abs(audio)))
    if peak < 1e-6:
        raise BuildError("sound is silent")
    target = 10 ** (target_db / 20.0)
    return np.clip(audio * (target / peak), -1.0, 1.0)


def prepare_sound(src: Path, window: list | None, max_seconds: float, mono: bool) -> np.ndarray:
    audio = decode_audio(src)
    if window:
        start = max(0, int(float(window[0]) * SR))
        end = min(audio.shape[0], int(float(window[1]) * SR))
        if end - start < int(0.01 * SR):
            raise BuildError(f"{src.name} window is empty")
        audio = audio[start:end]
    audio = trim_silence(audio, threshold_db=-46.0, pad_end=0.012)
    limit = int(max_seconds * SR)
    if audio.shape[0] > limit:
        audio = audio[:limit]
    if audio.shape[0] < int(0.012 * SR):
        raise BuildError(f"{src.name} is shorter than 12 ms after trimming")
    if mono:
        audio = audio.mean(axis=1, keepdims=True)
    audio = apply_fade(audio)
    return peak_normalize(audio)


def encode_mp3(wav_path: Path, mp3_path: Path, quality: int, extra_filter: str | None = None) -> None:
    cmd = ["ffmpeg", "-y", "-v", "error", "-i", str(wav_path)]
    if extra_filter:
        cmd.extend(["-af", extra_filter])
    cmd.extend(
        [
            "-codec:a",
            "libmp3lame",
            "-q:a",
            str(quality),
            "-joint_stereo",
            "1",
            "-ar",
            str(SR),
            "-ac",
            "2",
            str(mp3_path),
        ]
    )
    run(cmd)


def seamless_music(audio: np.ndarray, fade_seconds: float = 2.5) -> np.ndarray:
    audio = trim_silence(audio, threshold_db=-46.0, pad_end=0.04)
    fade = int(fade_seconds * SR)
    if audio.shape[0] <= fade * 4:
        raise BuildError("music is too short to loop")
    head = audio[:fade]
    tail = audio[-fade:]
    curve = np.linspace(0.0, np.pi / 2.0, fade, dtype=np.float32)[:, None]
    mixed = tail * np.cos(curve) + head * np.sin(curve)
    # The file starts on the sample just after `head` and ends on the last
    # sample of `head`, so playback wraps onto the next original sample.
    return np.concatenate([audio[fade:-fade], mixed], axis=0)


def ffprobe(path: Path) -> dict:
    raw = subprocess.check_output(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration,bit_rate,format_name:stream=codec_name,sample_rate,channels,width,height,codec_type,pix_fmt",
            "-of",
            "json",
            str(path),
        ],
        text=True,
    )
    return json.loads(raw)


def max_volume_db(path: Path) -> float:
    proc = subprocess.run(
        ["ffmpeg", "-v", "info", "-i", str(path), "-af", "volumedetect", "-f", "null", "-"],
        capture_output=True,
        text=True,
    )
    match = re.search(r"max_volume:\s*(-?[\d.]+|inf)\s*dB", proc.stderr)
    if not match or match.group(1) == "inf":
        raise BuildError(f"could not read the peak of {path}")
    return float(match.group(1))


def integrated_lufs(path: Path) -> float:
    proc = subprocess.run(
        ["ffmpeg", "-v", "info", "-i", str(path), "-af", "ebur128", "-f", "null", "-"],
        capture_output=True,
        text=True,
    )
    values = re.findall(r"\bI:\s*(-?[\d.]+)\s*LUFS", proc.stderr)
    if not values:
        raise BuildError(f"could not read loudness of {path}")
    return float(values[-1])


def leading_silence(path: Path) -> float:
    proc = subprocess.run(
        [
            "ffmpeg",
            "-v",
            "info",
            "-i",
            str(path),
            "-af",
            "silencedetect=noise=-40dB:d=0.008",
            "-f",
            "null",
            "-",
        ],
        capture_output=True,
        text=True,
    )
    match = re.search(
        r"silence_start:\s*(-?[\d.]+).*?silence_end:\s*([\d.]+)\s*\|\s*silence_duration:\s*([\d.]+)",
        proc.stderr,
        re.S,
    )
    if match and float(match.group(1)) <= 0.002:
        return float(match.group(3))
    return 0.0


def mp3_frame_modes(path: Path, count: int = 24) -> list[int]:
    """Channel mode of the first MP3 frames. 0 stereo, 1 joint stereo, 3 mono.

    LAME stores the VBR header in a plain-stereo frame, then joint-stereo audio.
    """
    data = path.read_bytes()
    index = 0
    if data[:3] == b"ID3" and len(data) > 10:
        size = (
            ((data[6] & 0x7F) << 21)
            | ((data[7] & 0x7F) << 14)
            | ((data[8] & 0x7F) << 7)
            | (data[9] & 0x7F)
        )
        index = 10 + size
    bitrates = [0, 32, 40, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320, 0]
    rates = [44100, 48000, 32000]
    modes: list[int] = []
    while index < len(data) - 4 and len(modes) < count:
        if data[index] == 0xFF and data[index + 1] & 0xE0 == 0xE0:
            bitrate_index = (data[index + 2] >> 4) & 0x0F
            rate_index = (data[index + 2] >> 2) & 0x03
            padding = (data[index + 2] >> 1) & 0x01
            if bitrate_index in (0, 15) or rate_index == 3:
                index += 1
                continue
            modes.append((data[index + 3] >> 6) & 0x03)
            frame = int(144 * bitrates[bitrate_index] * 1000 / rates[rate_index]) + padding
            index += max(frame, 1)
        else:
            index += 1
    return modes


def is_joint_stereo(path: Path) -> bool:
    modes = mp3_frame_modes(path)
    # Drop the VBR header frame when it is the only plain-stereo frame.
    audio = modes[1:] if modes[:1] == [0] else modes
    return bool(audio) and sum(mode == 1 for mode in audio) / len(audio) >= 0.9


def save_jpeg(arr: np.ndarray, path: Path, quality: int = 90) -> None:
    rgb = np.clip(arr * 255.0 + 0.5, 0, 255).astype(np.uint8)
    Image.fromarray(rgb, "RGB").save(
        path,
        "JPEG",
        quality=quality,
        optimize=True,
        subsampling=2,
        progressive=False,
    )


def load_rgb(path: Path) -> np.ndarray:
    image = Image.open(path).convert("RGB")
    if image.size != (1920, 1080):
        image = image.resize((1920, 1080), Image.Resampling.LANCZOS)
    return np.asarray(image).astype(np.float32) / 255.0


def refine_dark_wallpaper(src: Path, dest: Path) -> None:
    arr = load_rgb(src)
    red, green, blue = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2]
    lum = 0.2126 * red + 0.7152 * green + 0.0722 * blue
    curved = np.clip((lum - 0.5) * 1.06 + 0.5, 0.0, 1.0)
    ratio = curved / np.maximum(lum, 1e-4)
    out = np.clip(arr * ratio[:, :, None], 0.0, 1.0)
    strength = np.clip((np.minimum(red, green) - blue) * 1.5, 0.0, 1.0)
    strength *= (red > 0.18) & (green > 0.14) & (lum > 0.08)
    yellow = np.array([1.0, 0.9804, 0.0], dtype=np.float32)
    mix = strength[:, :, None] * 0.28
    out = out * (1.0 - mix) + yellow * mix
    height, width = lum.shape
    yy = np.linspace(-1.0, 1.0, height)[:, None]
    xx = np.linspace(-1.0, 1.0, width)[None, :]
    radius = np.sqrt((xx * 0.9) ** 2 + yy**2)
    vignette = np.clip((radius - 0.62) / 0.85, 0.0, 1.0) ** 1.35
    out *= 1.0 - vignette[:, :, None] * 0.32
    save_jpeg(np.clip(out, 0.0, 1.0), dest, quality=91)


def derive_light_wallpaper(src: Path, dest: Path) -> None:
    arr = load_rgb(src)
    red, green, blue = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2]
    lum = 0.2126 * red + 0.7152 * green + 0.0722 * blue
    height = lum.shape[0]
    lifted = np.clip(lum, 0.0, 1.0) ** 0.62
    light = 0.64 + 0.33 * lifted
    out = np.zeros_like(arr)
    out[:, :, 0] = light * 0.945
    out[:, :, 1] = light * 0.958
    out[:, :, 2] = np.clip(light * 1.015, 0.0, 1.0)
    yy = np.linspace(0.0, 1.0, height)[:, None]
    sky = np.clip((0.58 - yy) / 0.58, 0.0, 1.0) ** 1.1
    out[:, :, 0] += sky * 0.045
    out[:, :, 1] += sky * 0.055
    out[:, :, 2] += sky * 0.09
    horizon = np.exp(-((yy - 0.47) ** 2) / (2 * 0.075**2))
    out[:, :, 0] += horizon * 0.055
    out[:, :, 1] += horizon * 0.04
    strength = np.clip((np.minimum(red, green) - blue) * 3.2, 0.0, 1.0)
    strength *= (np.minimum(red, green) > blue + 0.035) & (lum > 0.035) & (red > 0.07)
    yellow = np.array([1.0, 0.98, 0.02], dtype=np.float32)
    mix = strength[:, :, None] * 0.9
    out = out * (1.0 - mix) + yellow * mix
    # The source grid is a one-pixel overlay. Lifting the exposure makes it
    # louder than the city, so a one-pixel blur folds it back into the haze.
    plate = Image.fromarray(np.clip(out * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB")
    soft = plate.filter(ImageFilter.GaussianBlur(radius=0.8))
    blurred = np.asarray(soft).astype(np.float32) / 255.0
    out = np.clip(out, 0.0, 1.0) * 0.35 + blurred * 0.65
    save_jpeg(np.clip(out, 0.0, 1.0), dest, quality=90)


def copy_wallpaper(src: Path, dest: Path) -> None:
    """Re-encode a pack-supplied light wallpaper as a baseline JPEG."""
    save_jpeg(load_rgb(src), dest, quality=90)


def render_icon(
    src: Path,
    size: int,
    background: tuple[float, float, float] = (15.0, 16.0, 21.0),
    foreground: tuple[float, float, float] = (255.0, 255.0, 255.0),
) -> Image.Image:
    image = Image.open(src).convert("RGBA")
    arr = np.asarray(image).astype(np.float32)
    coverage = np.clip((arr[:, :, 0] / 28.0) * (arr[:, :, 3] / 255.0), 0.0, 1.0)
    coverage = np.clip(coverage**0.85, 0.0, 1.0)
    background = np.array(background, dtype=np.float32)
    foreground = np.array(foreground, dtype=np.float32)
    rgb = background * (1.0 - coverage[:, :, None]) + foreground * coverage[:, :, None]
    plate = np.dstack([rgb, np.full(coverage.shape, 255.0)]).astype(np.uint8)
    icon = Image.fromarray(plate, "RGBA")
    return icon.resize((size, size), Image.Resampling.LANCZOS)


def strip_shader_comments(source: str) -> str:
    out: list[str] = []
    index = 0
    length = len(source)
    while index < length:
        if source.startswith("//", index):
            newline = source.find("\n", index)
            if newline < 0:
                break
            index = newline
            continue
        if source.startswith("/*", index):
            end = source.find("*/", index + 2)
            if end < 0:
                raise BuildError("shader has an unterminated block comment")
            index = end + 2
            continue
        out.append(source[index])
        index += 1
    return "".join(out)


def shader_problems(source: str, animated: bool) -> list[str]:
    problems: list[str] = []
    try:
        body = strip_shader_comments(source)
    except BuildError as exc:
        return [str(exc)]
    if "#version" in body or "gl_FragColor" in body or "gl_FragCoord" in body:
        problems.append("shader uses desktop GLSL entry points; Opera GX runs SkSL")
    pairs = {")": "(", "}": "{", "]": "["}
    stack: list[str] = []
    for char in body:
        if char in "({[":
            stack.append(char)
        elif char in ")}]":
            if not stack or stack[-1] != pairs[char]:
                problems.append("shader brackets are unbalanced")
                break
            stack.pop()
    else:
        if stack:
            problems.append("shader brackets are unbalanced")
    if "main(" not in body:
        problems.append("shader has no main()")
    uniforms = re.findall(
        r"\buniform\s+([A-Za-z_][A-Za-z0-9_]*)\s+([A-Za-z_][A-Za-z0-9_]*)\s*;",
        body,
    )
    names = set()
    for kind, name in uniforms:
        names.add(name)
        allowed = ALLOWED_UNIFORMS.get(name)
        if allowed is None or kind not in allowed:
            problems.append(f"uniform {kind} {name} is not an Opera GX shader input")
    if "iChunk" not in names or "iChunk.eval" not in body:
        problems.append("shader does not sample iChunk")
    if animated and "iFrame" not in names:
        problems.append("animated shader does not read iFrame")
    if not animated and "iFrame" in names:
        problems.append("still shader declares iFrame; give it an animation block or remove it")
    if "iMouse" in body:
        problems.append("shader uses iMouse, which keeps the effect expensive")
    return problems


def list_packs() -> list[Path]:
    root = REPO / "packs"
    return sorted(path for path in root.iterdir() if (path / "pack.json").is_file())


def load_pack(pack_id: str) -> dict:
    path = REPO / "packs" / pack_id / "pack.json"
    if not path.is_file():
        known = ", ".join(item.parent.name for item in list_packs()) or "(none)"
        raise BuildError(f"unknown pack {pack_id!r}. Packs: {known}")
    pack = load_json(path)
    pack["_path"] = str(path)
    return pack


def resolve_theme(pack: dict) -> dict:
    if pack.get("theme"):
        theme = pack["theme"]
        check_theme(theme)
        return theme
    base = load_json(REPO / "shared" / "theme.json")
    return merge_theme(base, pack.get("theme_overrides"))


def resolve_shaders(pack: dict) -> list[dict]:
    shaders = pack.get("shaders")
    if shaders:
        return shaders
    official = load_json(REPO / "packs" / "official" / "pack.json")
    return official["shaders"]


def resolve_music(pack: dict) -> Path:
    music = pack.get("music")
    if not music:
        music = load_json(REPO / "packs" / "official" / "pack.json")["music"]
    path = REPO / music
    if not path.is_file():
        raise BuildError(f"music file is missing: {music}")
    return path


def as_file_list(value, label: str) -> list[str]:
    if isinstance(value, str):
        files = [value]
    elif isinstance(value, list) and value and all(isinstance(item, str) and item for item in value):
        files = value
    else:
        raise BuildError(f"{label} needs a file path or a list of file paths")
    return files


def build_prebuilt_sounds(pack: dict, output: Path) -> dict[str, dict[str, list[str]]]:
    """Copy finished keyboard and browser files. Do not normalize them again."""
    spec = pack["sounds"]
    root = REPO / spec["root"]
    browser: dict[str, list[str]] = {}
    keyboard: dict[str, list[str]] = {}
    for slot in BROWSER_SLOTS:
        if slot not in spec["browser"]:
            raise BuildError(f"prebuilt browser sounds are missing {slot}")
        rels = as_file_list(spec["browser"][slot], f"browser {slot}")
        for rel in rels:
            src = root / rel
            if not src.is_file():
                raise BuildError(f"prebuilt browser sound is missing: {src.relative_to(REPO)}")
            dest = output / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, dest)
        browser[slot] = rels
    for slot in KEYBOARD_SLOTS:
        if slot not in spec["keyboard"]:
            raise BuildError(f"prebuilt keyboard sounds are missing {slot}")
        rels = as_file_list(spec["keyboard"][slot], f"keyboard {slot}")
        if slot == "TYPING_LETTER" and len(rels) != 1:
            raise BuildError("TYPING_LETTER must be exactly one file so typing does not rotate sounds")
        for rel in rels:
            src = root / rel
            if not src.is_file():
                raise BuildError(f"prebuilt keyboard sound is missing: {src.relative_to(REPO)}")
            dest = output / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, dest)
        keyboard[slot] = rels
    return {"browser_sounds": browser, "keyboard_sounds": keyboard}


def build_sounds(output: Path) -> dict[str, dict[str, list[str]]]:
    spec = load_json(REPO / "shared" / "sounds.json")
    browser: dict[str, list[str]] = {slot: [] for slot in BROWSER_SLOTS}
    keyboard: dict[str, list[str]] = {slot: [] for slot in KEYBOARD_SLOTS}
    sound_dir = output / "sound"
    key_dir = output / "keyboard"
    sound_dir.mkdir(parents=True)
    key_dir.mkdir(parents=True)
    with tempfile.TemporaryDirectory() as tmp:
        temp = Path(tmp)
        for item in spec["browser"]:
            slot = item["slot"]
            if slot not in browser:
                raise BuildError(f"unknown browser slot {slot}")
            src = REPO / "shared" / "source" / "audio" / "ui" / item["source"]
            audio = prepare_sound(src, item.get("window"), float(item["max_seconds"]), mono=False)
            wav_path = temp / (item["filename"] + ".wav")
            mp3_path = sound_dir / item["filename"]
            write_wav(wav_path, audio)
            encode_mp3(wav_path, mp3_path, quality=4)
            browser[slot].append(f"sound/{item['filename']}")
        for item in spec["keyboard"]:
            slot = item["slot"]
            if slot not in keyboard:
                raise BuildError(f"unknown keyboard slot {slot}")
            src = REPO / "shared" / "source" / "audio" / "ui" / item["source"]
            audio = prepare_sound(src, item.get("window"), float(item["max_seconds"]), mono=True)
            dest = key_dir / item["filename"]
            write_wav(dest, audio)
            keyboard[slot].append(f"keyboard/{item['filename']}")
    missing = [slot for slot, files in browser.items() if not files]
    missing += [slot for slot, files in keyboard.items() if not files]
    if missing:
        raise BuildError("sound map left slots empty: " + ", ".join(missing))
    return {"browser_sounds": browser, "keyboard_sounds": keyboard}


def install_music_copy(pack: dict, output: Path) -> str:
    src = REPO / pack["music"]
    if not src.is_file():
        raise BuildError(f"music file is missing: {pack['music']}")
    filename = pack.get("music_filename") or src.name
    dest = output / "music" / filename
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src, dest)
    return f"music/{filename}"


def build_music(src: Path, dest: Path) -> None:
    audio = seamless_music(decode_audio(src))
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        wav_path = Path(tmp) / "music.wav"
        write_wav(wav_path, audio)
        chosen = None
        for quality in (4, 3, 5, 2):
            encode_mp3(
                wav_path,
                dest,
                quality=quality,
                extra_filter="loudnorm=I=-16:TP=-1.5:LRA=11",
            )
            info = ffprobe(dest)
            bitrate = int(info["format"].get("bit_rate") or 0) / 1000.0
            print(f"  music q={quality} average {bitrate:.0f} kbps")
            if 145.0 <= bitrate <= 180.0:
                chosen = quality
                break
        if chosen is None:
            raise BuildError("music bitrate stayed outside 145-180 kbps")


def install_wallpaper_jpeg(src: Path, output: Path) -> str:
    if not src.is_file():
        raise BuildError(f"wallpaper is missing: {src}")
    if src.suffix.lower() not in {".jpg", ".jpeg"}:
        raise BuildError(f"wallpaper must be a JPEG so Opera GX can load it quickly: {src.name}")
    dest = output / "wallpaper" / src.name
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src, dest)
    return f"wallpaper/{src.name}"


def build_images(pack: dict, output: Path) -> dict[str, str]:
    icon_src = REPO / pack["icon"]
    if not icon_src.is_file():
        raise BuildError(f"icon is missing: {pack['icon']}")
    icons = output / "icons"
    icons.mkdir(parents=True)
    colors = pack.get("icon_colors") or {}
    background = tuple(colors.get("background", [15, 16, 21]))
    foreground = tuple(colors.get("foreground", [255, 255, 255]))
    for size, name in ((128, "icon_128.png"), (256, "icon_256.png"), (512, "icon_512.png")):
        render_icon(icon_src, size, background, foreground).save(icons / name, "PNG")
    app_icon_file = pack.get("app_icon_file", "app_icon/endfield.png")
    app_dest = output / app_icon_file
    app_dest.parent.mkdir(parents=True, exist_ok=True)
    render_icon(icon_src, 512, background, foreground).save(app_dest, "PNG")

    wall_dir = output / "wallpaper"
    wall_dir.mkdir(parents=True)
    wallpaper = pack["wallpaper"]
    if wallpaper.get("image"):
        relative = install_wallpaper_jpeg(REPO / wallpaper["image"], output)
        return {"dark": relative, "light": relative}
    dark_src = REPO / wallpaper["dark"]
    if not dark_src.is_file():
        raise BuildError(f"dark wallpaper is missing: {wallpaper['dark']}")
    refine_dark_wallpaper(dark_src, wall_dir / "dark.jpg")
    light = wallpaper.get("light", "derive")
    if light == "derive":
        derive_light_wallpaper(dark_src, wall_dir / "light.jpg")
    else:
        light_src = REPO / light
        if not light_src.is_file():
            raise BuildError(f"light wallpaper is missing: {light}")
        copy_wallpaper(light_src, wall_dir / "light.jpg")
    return {"dark": "wallpaper/dark.jpg", "light": "wallpaper/light.jpg"}


def build_support_files(pack: dict, output: Path) -> dict:
    shutil.copyfile(REPO / "shared" / "license.txt", output / "license.txt")
    shader_manifest = []
    shader_dir = output / "shader"
    shader_dir.mkdir(parents=True)
    for shader in resolve_shaders(pack):
        src = REPO / shader["path"]
        if not src.is_file():
            raise BuildError(f"shader is missing: {shader['path']}")
        text = src.read_text(encoding="utf-8")
        animated = "animation" in shader
        problems = shader_problems(text, animated)
        if problems:
            raise BuildError(f"{src.name}: " + "; ".join(problems))
        dest_name = src.name
        shutil.copyfile(src, shader_dir / dest_name)
        entry = {
            "id": shader.get("id") or slug(shader["name"]),
            "name": shader["name"],
            "path": f"shader/{dest_name}",
        }
        if animated:
            duration = shader["animation"]["duration"]
            steps = shader["animation"]["steps"]
            if not isinstance(duration, int) or not isinstance(steps, int):
                raise BuildError(f"{shader['name']} animation needs integer duration and steps")
            if duration < 1 or not 2 <= steps <= 60:
                raise BuildError(f"{shader['name']} animation should stay at 2-60 steps")
            entry["animation"] = {"duration": duration, "steps": steps}
        shader_manifest.append(entry)

    sites = load_json(REPO / "shared" / "webmodding" / "sites.json")
    page_styles = []
    web_dir = output / "webmodding"
    web_dir.mkdir(parents=True)
    copied: set[str] = set()
    override_dir = REPO / pack["webmodding"] if pack.get("webmodding") else None
    for group in sites["groups"]:
        relative = []
        for css in group["css"]:
            name = Path(css).name
            src = override_dir / name if override_dir and (override_dir / name).is_file() else REPO / "shared" / css
            if not src.is_file():
                raise BuildError(f"css is missing: {css}")
            dest_rel = f"webmodding/{src.name}"
            if src.name not in copied:
                shutil.copyfile(src, web_dir / src.name)
                copied.add(src.name)
            relative.append(dest_rel)
        page_styles.append(
            {
                "id": group["id"],
                "name": group.get("name") or group["id"],
                "css": relative,
                "matches": group["matches"],
            }
        )
    return {"shaders": shader_manifest, "page_styles": page_styles}


def slug(text: str) -> str:
    cleaned = re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")
    return cleaned or "item"


def wallpaper_face(image: str, text: str, shadow: str, label: str) -> dict:
    """Schema 2 wallpaper face. Static JPG, so there is no video first_frame."""
    return {
        "image": image,
        "speeddial_position": "top",
        "text_color": hex_color(text, f"{label} text"),
        "text_shadow": hex_color(shadow, f"{label} shadow"),
        "ui_settings": {
            "background_blur": 0,
            "background_opacity": 0,
            "focus_mode": False,
            "islands_opacity": 0,
            "vignette_strength": 35,
        },
    }


def hex_color(value: str, label: str) -> str:
    if not isinstance(value, str) or not re.fullmatch(r"#[0-9A-Fa-f]{6}", value):
        raise BuildError(f"{label} must be a #RRGGBB color")
    return value.upper()


def write_manifest(
    pack: dict,
    output: Path,
    sounds: dict,
    support: dict,
    theme: dict,
    images: dict,
    music_rel: str,
) -> None:
    wallpaper = pack["wallpaper"]
    app_icon = pack.get("app_icon") or {"id": pack["id"], "name": pack["name"]}
    app_icon_file = pack.get("app_icon_file", "app_icon/endfield.png")
    manifest = {
        "name": pack["name"],
        "description": pack["description"],
        "developer": {"name": pack["developer"]},
        "version": pack["version"],
        "manifest_version": 3,
        "icons": {
            "128": "icons/icon_128.png",
            "256": "icons/icon_256.png",
            "512": "icons/icon_512.png",
        },
        "mod": {
            "license": "license.txt",
            "schema_version": 2,
            "payload": {
                "app_icon": [
                    {
                        "id": app_icon["id"],
                        "name": app_icon["name"],
                        "path": app_icon_file,
                    }
                ],
                "background_music": [
                    {
                        "author": pack.get("music_author", "Gryphline"),
                        "id": pack.get("music_id", "endfield_main_theme"),
                        "name": pack.get("music_title") or "Endfield Main Theme",
                        "tracks": [music_rel],
                    }
                ],
                "browser_sounds": [
                    {
                        "id": pack.get("browser_sounds_id", "endfield_ui"),
                        "name": pack.get("browser_sounds_name", "Endfield UI"),
                        "sounds": sounds["browser_sounds"],
                    }
                ],
                "keyboard_sounds": [
                    {
                        "id": pack.get("keyboard_sounds_id", "endfield_keys"),
                        "name": pack.get("keyboard_sounds_name", "Endfield Keys"),
                        "sounds": sounds["keyboard_sounds"],
                    }
                ],
                "page_styles": support["page_styles"],
                "shaders": support["shaders"],
                "theme": [
                    {
                        "id": pack.get("theme_id", "endfield_palette"),
                        "name": pack.get("theme_name", "Endfield"),
                        "dark": theme["dark"],
                        "light": theme["light"],
                    }
                ],
                "wallpaper": [
                    {
                        "id": pack.get("wallpaper_id", "talos_ii"),
                        "name": pack.get("wallpaper_name", "Talos-II"),
                        "dark": wallpaper_face(
                            images["dark"],
                            wallpaper["dark_text_color"],
                            wallpaper["dark_text_shadow"],
                            "dark",
                        ),
                        "light": wallpaper_face(
                            images["light"],
                            wallpaper["light_text_color"],
                            wallpaper["light_text_shadow"],
                            "light",
                        ),
                    }
                ],
            },
        },
    }
    text = json.dumps(manifest, indent=2, ensure_ascii=False) + "\n"
    (output / "manifest.json").write_text(text, encoding="utf-8")


def iter_strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for item in value.values():
            yield from iter_strings(item)
    elif isinstance(value, list):
        for item in value:
            yield from iter_strings(item)


def validate_mod(mod_dir: Path) -> None:
    problems: list[str] = []

    def fail(message: str) -> None:
        problems.append(message)

    manifest_path = mod_dir / "manifest.json"
    if not manifest_path.is_file():
        raise BuildError(f"{mod_dir} has no manifest.json")
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise BuildError(f"manifest.json is not valid JSON: {exc}") from exc

    for key in ("name", "description", "version", "manifest_version", "developer", "icons", "mod"):
        if key not in manifest:
            fail(f"manifest is missing {key}")
    if manifest.get("manifest_version") != 3:
        fail("manifest_version must be 3")
    developer = manifest.get("developer") or {}
    if not developer.get("name"):
        fail("developer.name is missing")
    icons = manifest.get("icons") or {}
    if "512" not in icons:
        fail("icons.512 is required")
    mod = manifest.get("mod") or {}
    if mod.get("schema_version") != 2:
        fail("mod.schema_version must be 2 (app_icon and the list-shaped payload require it)")
    if not mod.get("license"):
        fail("mod.license is missing")
    payload = mod.get("payload") or {}
    for key in (
        "app_icon",
        "background_music",
        "browser_sounds",
        "keyboard_sounds",
        "page_styles",
        "shaders",
        "theme",
        "wallpaper",
    ):
        if key not in payload:
            fail(f"payload is missing {key}")
    # Schema 1 stored several of these as objects or bare path lists. Opera GX
    # rejects that mix once schema_version is 2, and rejects app_icon below 2.
    check_schema2_payload(payload, fail)

    referenced: list[str] = []
    if mod.get("license"):
        referenced.append(mod["license"])
    for icon_path in (manifest.get("icons") or {}).values():
        referenced.append(icon_path)
    for found in iter_strings(payload):
        if "/" in found and not found.startswith("https://") and not found.startswith("#"):
            referenced.append(found)

    seen: set[str] = set()
    for relative in referenced:
        if relative in seen:
            continue
        seen.add(relative)
        path = mod_dir / relative
        if not path.is_file():
            fail(f"missing file: {relative}")

    if problems:
        raise BuildError("manifest check failed:\n- " + "\n- ".join(problems))

    for relative in sorted(seen):
        path = mod_dir / relative
        suffix = path.suffix.lower()
        if suffix == ".png":
            validate_png(path, relative)
        elif suffix in {".jpg", ".jpeg"}:
            validate_jpeg(path, relative)
        elif suffix == ".mp3":
            validate_mp3(path, relative, music=relative.startswith("music/"))
        elif suffix == ".wav":
            validate_wav(path, relative)
        elif suffix == ".txt" and relative.startswith("shader/"):
            animated = shader_is_animated(payload, relative)
            found = shader_problems(path.read_text(encoding="utf-8"), animated)
            if found:
                fail(f"{relative}: " + "; ".join(found))
        elif suffix == ".css":
            text = path.read_text(encoding="utf-8")
            if not text.strip():
                fail(f"{relative} is empty")
            if text.count("{") != text.count("}"):
                fail(f"{relative} has unbalanced braces")
        elif suffix == ".txt":
            if not path.read_text(encoding="utf-8").strip():
                fail(f"{relative} is empty")
        else:
            fail(f"unexpected asset type: {relative}")

    if problems:
        raise BuildError("asset check failed:\n- " + "\n- ".join(problems))
    print(f"valid: {mod_dir}")


def component_list(value, label: str, fail) -> list:
    if not isinstance(value, list) or not value:
        fail(f"{label} must be a non-empty list of components")
        return []
    components = []
    for index, item in enumerate(value):
        if not isinstance(item, dict):
            fail(f"{label}[{index}] must be an object")
            continue
        if not isinstance(item.get("id"), str) or not item["id"]:
            fail(f"{label}[{index}] needs an id")
        if not isinstance(item.get("name"), str) or not item["name"]:
            fail(f"{label}[{index}] needs a name")
        components.append(item)
    return components


def sound_files(sounds, label: str, slot: str, fail) -> None:
    files = sounds.get(slot) if isinstance(sounds, dict) else None
    if not isinstance(files, list) or not files or not all(isinstance(item, str) and item for item in files):
        fail(f"{label}.{slot} needs a list of files")


def check_schema2_payload(payload: dict, fail) -> None:
    for item in component_list(payload.get("app_icon"), "app_icon", fail):
        if not isinstance(item.get("path"), str) or not item["path"]:
            fail(f"app_icon {item.get('id')} needs a path")

    for item in component_list(payload.get("background_music"), "background_music", fail):
        tracks = item.get("tracks")
        if not isinstance(tracks, list) or not tracks or not all(isinstance(track, str) and track for track in tracks):
            fail(f"background_music {item.get('id')} needs a tracks list")
        author = item.get("author")
        if author is not None and not isinstance(author, str):
            fail(f"background_music {item.get('id')} author must be a string")

    browser_sets = component_list(payload.get("browser_sounds"), "browser_sounds", fail)
    for item in browser_sets:
        sounds = item.get("sounds")
        if not isinstance(sounds, dict):
            fail(f"browser_sounds {item.get('id')} needs a sounds object")
            continue
        for slot in BROWSER_SLOTS:
            sound_files(sounds, f"browser_sounds {item.get('id')}", slot, fail)
        unknown = set(sounds) - set(BROWSER_SLOTS)
        if unknown:
            fail("unknown browser sound slots: " + ", ".join(sorted(unknown)))

    keyboard_sets = component_list(payload.get("keyboard_sounds"), "keyboard_sounds", fail)
    for item in keyboard_sets:
        sounds = item.get("sounds")
        if not isinstance(sounds, dict):
            fail(f"keyboard_sounds {item.get('id')} needs a sounds object")
            continue
        for slot in KEYBOARD_SLOTS:
            sound_files(sounds, f"keyboard_sounds {item.get('id')}", slot, fail)
        letters = sounds.get("TYPING_LETTER")
        if isinstance(letters, list) and len(letters) != 1:
            fail("TYPING_LETTER must be exactly one file so typing does not rotate sounds")
        unknown = set(sounds) - set(KEYBOARD_SLOTS)
        if unknown:
            fail("unknown keyboard sound slots: " + ", ".join(sorted(unknown)))

    for item in component_list(payload.get("page_styles"), "page_styles", fail):
        css = item.get("css")
        matches = item.get("matches")
        if not isinstance(css, list) or not css or not all(isinstance(path, str) and path for path in css):
            fail(f"page_styles {item.get('id')} needs a css list")
        if not isinstance(matches, list) or not matches:
            fail(f"page_styles {item.get('id')} needs matches")
            continue
        for pattern in matches:
            if not re.fullmatch(r"https://[A-Za-z0-9.*-]+/.*", str(pattern)):
                fail(f"match pattern looks wrong: {pattern}")

    for item in component_list(payload.get("shaders"), "shaders", fail):
        if not isinstance(item.get("path"), str) or not item["path"]:
            fail(f"shader {item.get('id')} needs a path")
        animation = item.get("animation")
        if animation is None:
            continue
        if not isinstance(animation, dict):
            fail(f"shader {item.get('id')} animation must be an object")
            continue
        duration = animation.get("duration")
        steps = animation.get("steps")
        if isinstance(duration, bool) or not isinstance(duration, int) or duration < 1:
            fail(f"shader {item.get('id')} animation.duration must be a positive integer")
        if isinstance(steps, bool) or not isinstance(steps, int) or not 2 <= steps <= 3600:
            fail(f"shader {item.get('id')} animation.steps must be an integer from 2 to 3600")

    for item in component_list(payload.get("theme"), "theme", fail):
        if not isinstance(item.get("dark"), dict) or not isinstance(item.get("light"), dict):
            fail(f"theme {item.get('id')} needs dark and light objects")
            continue
        try:
            check_theme({"dark": item["dark"], "light": item["light"]})
        except BuildError as exc:
            fail(str(exc))

    positions = {"top", "left", "right", "bottom"}
    ui_bounds = {
        "background_blur": (0, 100),
        "background_opacity": (0, 100),
        "islands_opacity": (0, 100),
        "vignette_strength": (0, 100),
    }
    for item in component_list(payload.get("wallpaper"), "wallpaper", fail):
        for mode in ("dark", "light"):
            face = item.get(mode)
            if not isinstance(face, dict):
                fail(f"wallpaper {item.get('id')} needs a {mode} object")
                continue
            if not isinstance(face.get("image"), str) or not face["image"]:
                fail(f"wallpaper {item.get('id')}.{mode} needs an image")
            for field in ("text_color", "text_shadow"):
                if not re.fullmatch(r"#[0-9A-Fa-f]{6}", str(face.get(field, ""))):
                    fail(f"wallpaper {item.get('id')}.{mode}.{field} must be #RRGGBB")
            position = face.get("speeddial_position")
            if position is not None and position not in positions:
                fail(f"wallpaper {item.get('id')}.{mode}.speeddial_position must be top, left, right, or bottom")
            settings = face.get("ui_settings")
            if settings is None:
                continue
            if not isinstance(settings, dict):
                fail(f"wallpaper {item.get('id')}.{mode}.ui_settings must be an object")
                continue
            for key, bounds in ui_bounds.items():
                if key not in settings:
                    continue
                value = settings[key]
                if isinstance(value, bool) or not isinstance(value, int) or not bounds[0] <= value <= bounds[1]:
                    fail(f"wallpaper {item.get('id')}.{mode}.ui_settings.{key} must be an integer from {bounds[0]} to {bounds[1]}")
            if "focus_mode" in settings and not isinstance(settings["focus_mode"], bool):
                fail(f"wallpaper {item.get('id')}.{mode}.ui_settings.focus_mode must be true or false")
            if face.get("image", "").lower().endswith((".mp4", ".webm")) and not face.get("first_frame"):
                fail(f"wallpaper {item.get('id')}.{mode} video needs a first_frame")


def shader_is_animated(payload: dict, relative: str) -> bool:
    shaders = payload.get("shaders") or []
    if not isinstance(shaders, list):
        return False
    for entry in shaders:
        if isinstance(entry, dict) and entry.get("path") == relative:
            return "animation" in entry
    return False


def validate_png(path: Path, relative: str) -> None:
    with Image.open(path) as image:
        image.verify()
    with Image.open(path) as image:
        if image.format != "PNG":
            raise BuildError(f"{relative} is not a PNG")
        width, height = image.size
        if image.mode not in {"RGB", "RGBA"}:
            raise BuildError(f"{relative} uses {image.mode}")
        if width != height:
            raise BuildError(f"{relative} is not square")
        expected = {
            "icons/icon_128.png": 128,
            "icons/icon_256.png": 256,
            "icons/icon_512.png": 512,
            "app_icon/endfield.png": 512,
        }
        if relative in expected and width != expected[relative]:
            raise BuildError(f"{relative} is {width}px, expected {expected[relative]}")
        if width < 128:
            raise BuildError(f"{relative} is smaller than 128px")
        arr = np.asarray(image.convert("RGB"))
        if int((arr.max(axis=2) > 200).sum()) < 40:
            raise BuildError(f"{relative} has no visible mark")


def validate_jpeg(path: Path, relative: str) -> None:
    with Image.open(path) as image:
        image.verify()
    with Image.open(path) as image:
        if image.format != "JPEG":
            raise BuildError(f"{relative} is not a JPEG")
        width, height = image.size
        if width < 1600 or height < 900:
            raise BuildError(f"{relative} is {width}x{height}, need at least 1600x900")
        if image.mode != "RGB":
            raise BuildError(f"{relative} is {image.mode}, need RGB")


def validate_mp3(path: Path, relative: str, music: bool) -> None:
    info = ffprobe(path)
    streams = [item for item in info.get("streams", []) if item.get("codec_type") == "audio"]
    if not streams or streams[0].get("codec_name") != "mp3":
        raise BuildError(f"{relative} is not an MP3")
    stream = streams[0]
    if int(stream.get("channels") or 0) != 2:
        raise BuildError(f"{relative} is not stereo")
    if int(stream.get("sample_rate") or 0) != SR:
        raise BuildError(f"{relative} is not {SR} Hz")
    duration = float(info["format"]["duration"])
    if duration <= 0:
        raise BuildError(f"{relative} has no duration")
    if not is_joint_stereo(path):
        raise BuildError(f"{relative} is not joint stereo")
    peak = max_volume_db(path)
    if music:
        bitrate = int(info["format"].get("bit_rate") or 0) / 1000.0
        if not 145.0 <= bitrate <= 180.0:
            raise BuildError(f"{relative} is {bitrate:.0f} kbps, need 145-180")
        if duration < 15:
            raise BuildError(f"{relative} is too short for a music loop")
        loudness = integrated_lufs(path)
        if not -20.0 <= loudness <= -13.0:
            raise BuildError(f"{relative} is {loudness:.1f} LUFS, expected around -16")
        if peak > -0.4:
            raise BuildError(f"{relative} peaks at {peak:.1f} dB")
    else:
        if not 0.02 <= duration <= 10.0:
            raise BuildError(f"{relative} lasts {duration:.2f}s")
        if not -26.0 <= peak <= -10.0:
            raise BuildError(f"{relative} peaks at {peak:.1f} dB")
        silence = leading_silence(path)
        if silence > 0.03:
            raise BuildError(f"{relative} has {silence * 1000:.0f} ms of leading silence")


def validate_wav(path: Path, relative: str) -> None:
    info = ffprobe(path)
    streams = [item for item in info.get("streams", []) if item.get("codec_type") == "audio"]
    if not streams or streams[0].get("codec_name") != "pcm_s16le":
        raise BuildError(f"{relative} is not 16-bit PCM WAV")
    stream = streams[0]
    if int(stream.get("sample_rate") or 0) != SR:
        raise BuildError(f"{relative} is not {SR} Hz")
    duration = float(info["format"]["duration"])
    if not 0.015 <= duration <= 0.35:
        raise BuildError(f"{relative} lasts {duration:.3f}s")
    peak = max_volume_db(path)
    if not -22.0 <= peak <= -10.0:
        raise BuildError(f"{relative} peaks at {peak:.1f} dB")
    silence = leading_silence(path)
    if silence > 0.012:
        raise BuildError(f"{relative} has {silence * 1000:.0f} ms of leading silence")


def build(pack_id: str) -> Path:
    pack = load_pack(pack_id)
    if pack.get("status") == "template":
        raise BuildError(
            f"{pack_id} is the template. Copy packs/_template, set status to ready, "
            "and add an icon plus wallpapers. See packs/_template/ANLEITUNG.md."
        )
    for tool in ("ffmpeg", "ffprobe"):
        if shutil.which(tool) is None:
            raise BuildError(f"{tool} is not installed")
    theme = resolve_theme(pack)
    output = REPO / pack["output"]
    if output.exists():
        shutil.rmtree(output)
    output.mkdir(parents=True)
    print(f"building {pack['name']} -> {output.relative_to(REPO)}")
    images = build_images(pack, output)
    print("  images ready")
    if pack.get("music_copy"):
        music_rel = install_music_copy(pack, output)
    else:
        build_music(resolve_music(pack), output / "music" / "endfield_main_theme.mp3")
        music_rel = "music/endfield_main_theme.mp3"
    if pack.get("sounds"):
        sounds = build_prebuilt_sounds(pack, output)
    else:
        sounds = build_sounds(output)
    print("  audio ready")
    support = build_support_files(pack, output)
    license_src = REPO / pack["license"] if pack.get("license") else REPO / "shared" / "license.txt"
    if not license_src.is_file():
        raise BuildError(f"license is missing: {license_src}")
    shutil.copyfile(license_src, output / "license.txt")
    write_manifest(pack, output, sounds, support, theme, images, music_rel)
    validate_mod(output)
    return output


def self_test() -> None:
    theme = load_json(REPO / "shared" / "theme.json")
    check_theme(theme)
    broken = json.loads(json.dumps(theme))
    broken["dark"]["gx_secondary_base"]["l"] = 40
    try:
        check_theme(broken)
    except BuildError:
        pass
    else:
        raise BuildError("self-test missed an out-of-range secondary color")
    hud = (REPO / "shared" / "shaders" / "tactical_hud.txt").read_text(encoding="utf-8")
    visor = (REPO / "shared" / "shaders" / "tactical_visor.txt").read_text(encoding="utf-8")
    if shader_problems(hud, True) or shader_problems(visor, False):
        raise BuildError("self-test rejected the shipped shaders")
    if not shader_problems("uniform float made_up;\nvec4 main(vec2 xy) { return vec4(0.0); }", False):
        raise BuildError("self-test accepted a bad shader")
    print("self-test ok")


def main() -> int:
    parser = argparse.ArgumentParser(description="Build and validate an Endfield Opera GX mod.")
    parser.add_argument("pack", nargs="?", help="Pack id, for example official")
    parser.add_argument("--list", action="store_true", help="List packs")
    parser.add_argument("--validate", metavar="DIR", help="Validate an unpacked mod directory")
    parser.add_argument("--self-test", action="store_true", help="Check the validator itself")
    args = parser.parse_args()
    try:
        if args.list:
            for path in list_packs():
                pack = load_json(path / "pack.json")
                print(f"{path.name:16} {pack.get('status', ''):10} {pack.get('name', '')}")
            return 0
        if args.self_test:
            self_test()
            return 0
        if args.validate:
            validate_mod(Path(args.validate).resolve())
            return 0
        if not args.pack:
            parser.print_help()
            return 2
        build(args.pack)
        return 0
    except BuildError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
