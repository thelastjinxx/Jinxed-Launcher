#!/usr/bin/env python3
"""Jinxed Launcher - a performance-focused Minecraft Java launcher for Linux (dark mode).

Standard library only. The window needs Tkinter:  sudo apt install python3-tk
Features: tuned JVM profiles, one-click Fabric/Quilt performance mods (Sodium, Lithium,
FerriteCore...), mod and resource pack search (Modrinth), separate instances (own version, loader, mods and saves), video-settings
presets, GameMode / dedicated GPU, offline + Microsoft login, and an accent colour slider.
"""
import base64
import colorsys
import glob
import hashlib
import json
import os
import platform
import queue
import re
import shlex
import shutil
import subprocess
import sys
import threading
import time
import uuid
import webbrowser
import zipfile
import zlib
import urllib.error
import urllib.parse
import urllib.request
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

try:
    import tkinter as tk
    from tkinter import colorchooser, filedialog, messagebox, ttk
except ImportError:
    sys.exit("Tkinter is missing. Install it with:  sudo apt install python3-tk")

APP_VER = "0.5"
UA = {"User-Agent": "Jinxed-Launcher/" + APP_VER}
ROOT = Path.home() / ".jinxed-launcher"
MC = ROOT / "minecraft"      # shared: versions, libraries, assets
DEFAULT_GAME = ROOT / "game"  # the "Default" instance (kept so existing worlds and mods carry over)
INSTANCES = ROOT / "instances"  # every other instance lives in its own folder here
GAME = DEFAULT_GAME           # ACTIVE instance folder: saves, mods, options, logs (see use_instance)
CFG = ROOT / "config.json"
MANIFEST = "https://piston-meta.mojang.com/mc/game/version_manifest_v2.json"
FABRIC_META = "https://meta.fabricmc.net/v2"
QUILT_META = "https://meta.quiltmc.org/v3"
# Mod loaders that ship a version profile through a Fabric-style meta API.
# "mods" is what Modrinth is asked for (Quilt can also run most Fabric mods).
LOADERS = {
    "fabric": {"name": "Fabric", "meta": FABRIC_META, "mods": ["fabric"]},
    "quilt": {"name": "Quilt", "meta": QUILT_META, "mods": ["quilt", "fabric"]},
}
ICON_B64 = """
iVBORw0KGgoAAAANSUhEUgAAAEAAAABACAMAAACdt4HsAAABIFBMVEWEfYmBeYd/doV/coZ5cn93cHyBao5yand6YIp5VJBsZXBm
W21fUGh1RpFgRGxiN3ZdLHNORlNJPVBIMVVPJlw7NT81MDgyLDY1JjwqJi0mJSZaHnlLHVlYDoZOD2xEG1RDFFVBDVpBDUMuIDYj
ICQ4F0knGDA4DkQ4CEUpDTgfHiAdGh8dFh8YFhkbER4VEBgQEBAcCiIWCRoRChQMCwwJCgkJBwpTBIJAA2E3A1U1BDYuBEUvAjEt
ACQpAzooASYgAy0lABkeARgVBR4WARwQAhgQABkWAQ8XAA8TAAwPAgsKBQwIBAcKAgwKAQoLAAgIAAYEBAQDAgMEAQYCAQIBAQEE
AAYEAAMCAAQCAAMCAAEBAAIBAAEBAAAAAAEAAABrYaBrAAAHaElEQVR42nXXCVvaShQGYFRaLYq2solKFNmKIErCajTGBrCyiiHI
Jvn//+J+Z2bCcqVfC+0jz7yeM5OZBFerpSi3uVz2On4aDoeCgUDg+Pj41yIHBwd40f/wY3wYCAaDoXA4fBqPX2duMjc3LrNDwm0u
m4nHIRAhgIOD/f19j8ezu/uNsot41rIfuMlkXMOhI2TXhQMC2HC3e9uFbG1tbW9vu1eyFbi5BgCBtSEE3oUj7LMC3NtbNHyLjf+2
iHs/w4Bh93+CM573QDUAWClhAXjiGQYMzZZo4zoeDgUCPp/v16/Dw8UksBJYFy7XqgCAV4Aa2q1WgarIhGOxkxMQx4xwZtEtBNea
ACDuGo040WZzmU0mk0LwLYRd1sRCYDMhgNMlMOxCyCWT6fQqwARaQLd756sA4FQAHx9Ds1vPp5FUIpE4OUEPaOKACRi/t7f3nYd3
wQW3JxwGgMEAMF5Pq9Vq9BK5QHyBY2cp9vZ+8AhjSwgrAF0NulqRyhGRM7/fR8tJwA+vF38pAsGCspkUAI9paFUNUfFXVbW0nvAF
hICRaOuS5yLh4zXQpegJLYFWXq0Y9krS/hMheL1nqx8oNBFccIDhcGzKelXSreFkMBhMJpPpaJo6P+Hb4uDIezZ4H70PKCNzYPxY
CJ5QSACjlqFXy7ptOb/GsgGIjXXojdiDKfvxfD62OeCiafAEHcBUDKpgCcxs9TLGt+avo68AL2F7NxgEMAbQqnNgOhPjLQJiMSb8
xBwIwLYFwIXdgABMZROQTLLjwfcV2Pn+fccBhqPpaNxSGoaurgCfAKLpZBhdBHz+ZQu2PbUN7x6A7zvbbgf4eG/VG0Z+DZgxADsL
V7V/dQ4I+LFHl/aOe2c3EAAwGraVWs0wNgOxkwt/ZBOwt/ONAab5YXbkRh0ALqTpnAPzia1WVGwtXIIXZwCsz+UqCGBv95vnmAOt
OlLTKsZ8Op1R5pPxTJWq2FrRy6gEwBpM2AfT6WhmeL20uQDs7vMKhkq9IdfrerWxesVWImVna2EOrOUH9SPsLRI8DGibplmvMUCr
deosDdRT1ypVnmi0oqJDEVnOH/GdiQOTAyPMYaPe6TR0Ta1WKhiHt3K5s1qOhA1+RrV4j46O6HXkpfEHDBi3lQaAbgfXAs4UTSOo
XK6PR2ORgSlFpHP/T5YjHhx3h/8HqIG8TtFUqVy3Z4sCTEnCKXXup/xcAoeHTgsAum8QOh05r6dFBWtARGIHHQxexeECKJkmAXLn
jWro4GDFwVhBzyvAp4n1kCTpnBdBggOcLIBWl4Bm3cBEsvVbAnPbZKsJAWEEvQg4IWCEvdgwFFZAp6ZX1Q7WsdEYrCzCHAuNNlXp
UgiikJ8XBIxNRcb6Kh0OVFT7X9EiOPQvzp06UAgDJhyQW61Wp2ng+pkN6KpdG0o/GMzUchQzid3hrIg/QcDULCg5w8jLitJUCLBn
G38/jojIZSKVIsDpI5Fwldojs1C4zeXzOQhKXpMAfP4DkFJ8/AVr4tx/nhCTqCg5Em4FMN5YwdjWpN8QrtgNBgIUqqD/0Vboxs4E
mQGm9U+AEhXC+flFioBp+5aSzULIJlPlitW35v8Aqhh/hTABraRSrkJ/zgEmJNOpSNTqvw821IBDqgwglbqnPq4AXF0xYNa+oZCQ
zTOgDWETgBbuH5B7BEVcCWDKARA32WwyEYn2S/3++9cSpgQ8PAghxYB7BpQybDwKuMklU1K0Xyy1+4MBPx7pHORnNQH3D0/4w4Qr
BtxTC6UMBQ+JDlAotvt9a62GOQMqABAm0FxywC5dExAPX6OKZFqKFgtFNIFjnaVKR9zAmuBup1UeGMAIPl4ACJ5RUUWWKgBQLFnR
crWqskNSipStiT1nwNOTI7DhHCjG8ex+Go47QKGAEt7VqqbXajo98ZQBTGeTVeDp8X4FwMM/viycUicMuIPQ11S99oKbtv6gVSTr
c4pl1KsPT8+OwIY/CAAJxyBcZzAHlwQU+ppWe2m+4IzUCZhMZh9zBiC8BL6irru+XSAgFIvR95Bk7DxBLRT7uM80m3Ie0atRthCW
/vvp+c+zIB4fQTwyoBimCkIgYmHcjBO5HHaVktdrym3eqOVrefU3u1t19PunPxRGPJLAgUKYvgThhRqA0CNhIpXW6YCQa4b8UtN/
s3uc+sDHc+KRZwFQFaeYzXgcTwX0ZJDM5pSmbMivzZfa072m0yXwZ5k1ICQE+iaWwSUBJJ7Nyc1uV5Zfer3X19pTno36+/eL4Lpr
24VgKMRLiF+z4fhCh8OpVeo1ZaXXazabr3n5BfnLshkILYAMRt/e3WEpW+2m0n176yGy/MojFDYNm4EMOxoYUGq3C28UVCFTHSx/
RR20FI/PDGgHg+vAzZ0A3pz0lGZvQfAinnkAWPZt0JkFpwQH+HCEZrPXXRAv6wAO/CIbwK7AYpvSp3zwvPFp6NF7c9nJHwco2PbX
4+vz83MyWQfY2ybgrtgfLGJZFnujf+h7A1cWM7FiiGl8dhXuRAoiRUqp1BZBK3itCkx5ZWv5/Pz8H3DXTh+KDO9zAAAAAElFTkSu
QmCC
"""
FONT = "DejaVu Sans Mono"

def palette(h):
    """Dark-mode palette tinted by an accent hue (0-359)."""
    def c(l, s):
        r, g, b = colorsys.hls_to_rgb((h % 360) / 360.0, l, s)
        return "#%02x%02x%02x" % (int(r * 255), int(g * 255), int(b * 255))
    return dict(bg=c(0.035, 0.35), panel=c(0.055, 0.35), card=c(0.08, 0.35), line=c(0.26, 0.55),
                accent=c(0.55, 0.80), text=c(0.87, 0.10), dim=c(0.56, 0.08))


PROFILES = ("Low-end", "Balanced", "High-end")
PROFILE_INFO = {
    "Low-end": "small heap, short GC pauses, light video settings",
    "Balanced": "tuned G1GC, medium render distance",
    "High-end": "ZGC for steady frame times (Java 21+), long view distance",
}
# options.txt values per profile (best effort: the game ignores keys it does not know)
VIDEO = {
    "Low-end": {"renderDistance": "8", "simulationDistance": "5", "graphicsMode": "0", "particles": "2",
                "entityDistanceScaling": "0.5", "maxFps": "60", "enableVsync": "false", "biomeBlendRadius": "0",
                "mipmapLevels": "0", "entityShadows": "false", "ao": "false", "cloudRenderMode": '"off"'},
    "Balanced": {"renderDistance": "12", "simulationDistance": "8", "graphicsMode": "1", "particles": "1",
                 "entityDistanceScaling": "0.75", "maxFps": "120", "enableVsync": "false", "biomeBlendRadius": "2",
                 "mipmapLevels": "2", "entityShadows": "false", "ao": "true", "cloudRenderMode": '"fast"'},
    "High-end": {"renderDistance": "16", "simulationDistance": "10", "graphicsMode": "1", "particles": "0",
                 "entityDistanceScaling": "1.0", "maxFps": "260", "enableVsync": "false", "biomeBlendRadius": "3",
                 "mipmapLevels": "4", "entityShadows": "true", "ao": "true", "cloudRenderMode": '"true"'},
}
OPT_MODS = [
    ("sodium", "Sodium", "rendering engine, the big FPS boost"),
    ("lithium", "Lithium", "game logic, physics, ticking"),
    ("ferrite-core", "FerriteCore", "much lower RAM use"),
    ("modernfix", "ModernFix", "faster loading, fewer stutters"),
    ("entityculling", "Entity Culling", "skips entities you cannot see"),
    ("immediatelyfast", "ImmediatelyFast", "faster HUD, text and entities"),
    ("moreculling", "More Culling", "skips hidden blocks and models"),
    ("sodium-extra", "Sodium Extra", "extra video toggles"),
    ("dynamic-fps", "Dynamic FPS", "cuts FPS when unfocused"),
]

DEFAULT_CFG = {
    "hue": 350, "hide_logs": False, "version": "1.21.11", "loader": "fabric", "snapshots": False,
    "profile": "Balanced", "ram": 4096, "java": "", "jvm_args": "", "gamemode": True, "gpu": False,
    "instance_paths": {}, "opt_sel": [m[0] for m in OPT_MODS], "installed": {}, "ms_client_id": "",
    "account": {"type": "offline", "name": "Player"},
    "instance": "Default", "instances": {},
    "installed_packs": {}, "pack_any_version": False,
}


def sys_ram_mb():
    try:
        for ln in open("/proc/meminfo"):
            if ln.startswith("MemTotal"):
                return int(ln.split()[1]) // 1024
    except Exception:
        pass
    return 8192


def recommended_ram(profile):
    cap = {"Low-end": 3072, "Balanced": 6144, "High-end": 8192}[profile]
    frac = 0.4 if profile == "Low-end" else 0.5
    return int(max(1536, min(cap, sys_ram_mb() * frac)) // 512 * 512)


def jvm_flags(profile, java_ver):
    base = ["-XX:+DisableExplicitGC", "-XX:+PerfDisableSharedMem"]
    if profile == "Low-end":
        return base + ["-XX:+UseG1GC", "-XX:MaxGCPauseMillis=100", "-XX:G1ReservePercent=15"]
    if profile == "High-end" and java_ver >= 21:
        return base + ["-XX:+UseZGC"] + (["-XX:+ZGenerational"] if java_ver < 23 else [])
    return base + [
        "-XX:+UseG1GC", "-XX:+ParallelRefProcEnabled", "-XX:MaxGCPauseMillis=200",
        "-XX:+UnlockExperimentalVMOptions", "-XX:G1NewSizePercent=30", "-XX:G1MaxNewSizePercent=40",
        "-XX:G1HeapRegionSize=8M", "-XX:G1ReservePercent=20", "-XX:G1HeapWastePercent=5",
        "-XX:G1MixedGCCountTarget=4", "-XX:InitiatingHeapOccupancyPercent=15",
        "-XX:G1MixedGCLiveThresholdPercent=90", "-XX:G1RSetUpdatingPauseTimePercent=5",
        "-XX:SurvivorRatio=32", "-XX:MaxTenuringThreshold=1"]


def launch_env(cfg):
    env = os.environ.copy()
    if cfg.get("gpu"):
        if os.path.exists("/proc/driver/nvidia"):
            env.update({"__NV_PRIME_RENDER_OFFLOAD": "1", "__GLX_VENDOR_LIBRARY_NAME": "nvidia"})
        else:
            env["DRI_PRIME"] = "1"
    return env


def apply_video(profile):
    GAME.mkdir(parents=True, exist_ok=True)
    f = GAME / "options.txt"
    lines = f.read_text().splitlines() if f.exists() else []
    if f.exists() and not (GAME / "options.txt.bak").exists():
        shutil.copy(f, GAME / "options.txt.bak")
    d = dict(VIDEO[profile])
    out = []
    for ln in lines:
        k = ln.split(":", 1)[0]
        out.append(("%s:%s" % (k, d.pop(k))) if k in d else ln)
    out += ["%s:%s" % kv for kv in d.items()]
    f.write_text("\n".join(out) + "\n")


def ensure_icon():
    ROOT.mkdir(parents=True, exist_ok=True)
    p = ROOT / "icon.png"
    p.write_bytes(base64.b64decode(ICON_B64))
    return p


FROZEN = getattr(sys, "frozen", False)   # True when running as the compiled program


def install_shortcut():
    """Adds Jinxed Launcher (with its icon) to the desktop app menu AND the desktop."""
    icon = ensure_icon()
    d = Path.home() / ".local" / "share" / "applications"
    d.mkdir(parents=True, exist_ok=True)
    f = d / "jinxed-launcher.desktop"
    if FROZEN:   # compiled program: run the file itself (its __file__ is a temp folder that disappears)
        exe = Path(sys.executable).resolve()
        cmd, wd = '"%s"' % exe, exe.parent
    else:
        script = Path(__file__).resolve()
        cmd, wd = 'python3 "%s"' % script, script.parent
    f.write_text("[Desktop Entry]\nName=Jinxed Launcher\nComment=Performance-focused Minecraft launcher\n"
                 "Exec=%s\nPath=%s\nIcon=%s\nType=Application\nTerminal=false\nCategories=Game;\n"
                 "StartupWMClass=Jinxed\n" % (cmd, wd, icon))
    try:
        f.chmod(0o755)
        subprocess.run(["update-desktop-database", str(d)], capture_output=True, timeout=20)
    except Exception:
        pass
    try:   # also put an icon on the Desktop
        try:
            dt_name = subprocess.run(["xdg-user-dir", "DESKTOP"], capture_output=True, text=True, timeout=10).stdout.strip()
        except Exception:   # xdg-user-dir not installed: fall back to ~/Desktop
            dt_name = ""
        dt = Path(dt_name) if dt_name else Path.home() / "Desktop"
        if dt.is_dir():
            shutil.copy2(f, dt / "jinxed-launcher.desktop")
            (dt / "jinxed-launcher.desktop").chmod(0o755)
            subprocess.run(["gio", "set", str(dt / "jinxed-launcher.desktop"), "metadata::trusted", "true"],
                           capture_output=True, timeout=10)   # lets the desktop run it on double-click
    except Exception:
        pass
    return f


# ───────────────────────── config / http helpers ─────────────────────────

# The three HTML buttons. The owner sets them while running this .py file, and the release build
# bundles the same file, so people who download a release can open them but not change them.
HTML_FILE = Path(__file__).with_name("html_buttons.json")
HTML_EDITABLE = not getattr(sys, "frozen", False)


def load_html_buttons():
    try:
        data = json.loads(HTML_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        data = []
    buttons = []
    for i in range(3):
        d = data[i] if isinstance(data, list) and i < len(data) and isinstance(data[i], dict) else {}
        buttons.append({"name": str(d.get("name") or "Option %d" % (i + 1)), "html": str(d.get("html") or ""),
                        "file": str(d.get("file") or "")})
    return buttons


_read_html_buttons = load_html_buttons
_html_cache = {}


def load_html_buttons():
    try:
        st = HTML_FILE.stat()
        key = (str(HTML_FILE), st.st_mtime_ns, st.st_size)
    except OSError:
        key = (str(HTML_FILE), None, None)
    if key not in _html_cache:
        _html_cache.clear()
        _html_cache[key] = _read_html_buttons()
    return list(_html_cache[key])


def load_cfg():
    cfg = json.loads(json.dumps(DEFAULT_CFG))
    try:
        cfg.update(json.loads(CFG.read_text()))
    except Exception:
        pass
    return ensure_instances(cfg)


# ── Bedrock Edition (added by add_bedrock.py)
def bedrock_find(cfg):
    """Finds a way to start Minecraft Bedrock. Returns (what_to_run, kind, label) or None.
    kind is "uri" (a Windows app link) or "exec" (a command list)."""
    custom = str(cfg.get("bedrock_path") or "").strip()
    if custom and Path(custom).exists():
        return ([custom], "exec", "your chosen launcher: %s" % custom)
    if sys.platform == "win32":
        try:
            import winreg
            winreg.CloseKey(winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, "minecraft"))
            return ("minecraft:", "uri", "Minecraft Bedrock (Microsoft Store)")
        except OSError:
            return None
    if sys.platform == "darwin":
        return None
    for exe in ("mcpelauncher-ui-qt", "minecraft-bedrock-launcher"):
        w = shutil.which(exe)
        if w:
            return ([w], "exec", "mcpelauncher (%s)" % w)
    fp = shutil.which("flatpak")
    if fp:
        try:
            if subprocess.run([fp, "info", "io.mrarm.mcpelauncher"], capture_output=True, timeout=15).returncode == 0:
                return ([fp, "run", "io.mrarm.mcpelauncher"], "exec", "mcpelauncher (Flatpak)")
        except Exception:
            pass
    home = Path.home()
    for d in (home / "Applications", home / "Downloads", home / ".local" / "bin", home / "Desktop", home):
        try:
            for f in sorted(d.glob("*.AppImage")):
                n = f.name.lower()
                if "bedrock" in n or "mcpe" in n:
                    return ([str(f)], "exec", "AppImage (%s)" % f.name)
        except OSError:
            pass
    return None


def bedrock_preview_available():
    if sys.platform != "win32":
        return False
    try:
        import winreg
        winreg.CloseKey(winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, "minecraft-preview"))
        return True
    except OSError:
        return False


def bedrock_launch(target, kind="exec"):
    """Starts Bedrock without waiting for it, so closing Jinxed doesn't close the game."""
    if kind == "uri":
        os.startfile(target)   # Windows only
        return
    kw = {"stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL, "stdin": subprocess.DEVNULL}
    if sys.platform == "win32":
        kw["creationflags"] = 0x00000008 | 0x00000200   # detached, own process group
    else:
        kw["start_new_session"] = True
    subprocess.Popen(target, **kw)


def save_cfg(cfg):
    ROOT.mkdir(parents=True, exist_ok=True)
    CFG.write_text(json.dumps(cfg, indent=2))
    os.chmod(CFG, 0o600)  # holds login tokens


# ── instances: each has its own version, loader, mods, saves, RAM and JVM args.
# The active instance's settings live in the normal top-level cfg keys, so the rest of the
# launcher works unchanged; switching swaps them in and out of cfg["instances"].
INST_KEYS = ("version", "loader", "installed", "installed_packs", "ram", "jvm_args", "profile")


INSTANCE_PATHS = {}            # name -> folder, only for instances created in a chosen location
MARKER = ".jinxed-instance"    # written into those folders, so we know the folder is really ours


def instance_dir(name):
    if name == "Default":
        return DEFAULT_GAME
    custom = INSTANCE_PATHS.get(name)
    return Path(custom) if custom else INSTANCES / name


def instance_missing(name):
    """True if a custom-location instance folder is gone (moved, deleted, drive not mounted)."""
    return name in INSTANCE_PATHS and not (instance_dir(name) / MARKER).is_file()


def new_instance_dir(chosen, cfg):
    """Checks the folder picked for a new instance. Returns (folder, problem); problem is '' if it's usable."""
    path = Path(chosen).expanduser()
    if not path.is_absolute():
        return None, "The location must be a full path"
    if not path.parent.is_dir():
        return None, "That location does not exist: %s" % path.parent
    folder = path.resolve()
    for other in [MC] + [instance_dir(n) for n in cfg["instances"]]:
        if other.resolve() == folder or other.resolve() in folder.parents:
            return None, "Pick a spot outside the launcher's other game folders"
    if folder.exists() and (not folder.is_dir() or os.path.ismount(folder) or any(folder.iterdir())):
        return None, "Type a new folder name: %s is already in use" % folder
    return folder, ""


def drives_dir():
    """Where Linux mounts external drives, if one is plugged in; otherwise the usual instances folder."""
    user = os.environ.get("USER", "")
    for d in (Path("/media") / user, Path("/run/media") / user):
        try:
            if user and any(d.iterdir()):
                return d
        except OSError:
            pass
    INSTANCES.mkdir(parents=True, exist_ok=True)
    return INSTANCES


def use_instance(name):
    global GAME
    GAME = instance_dir(name)


def ensure_instances(cfg):
    insts = cfg.setdefault("instances", {})
    insts.setdefault("Default", {})
    INSTANCE_PATHS.clear()
    INSTANCE_PATHS.update(cfg.setdefault("instance_paths", {}))
    if cfg.get("instance") not in insts:
        cfg["instance"] = "Default"
    return cfg


def instance_names(cfg):
    return ["Default"] + sorted(n for n in cfg["instances"] if n != "Default")


def snapshot(cfg):
    return json.loads(json.dumps({k: cfg[k] for k in INST_KEYS if k in cfg}))


def switch_instance(cfg, name):
    ensure_instances(cfg)
    if name not in cfg["instances"]:
        raise KeyError(name)
    cfg["instances"][cfg["instance"]] = snapshot(cfg)
    cfg["instance"] = name
    snap = cfg["instances"][name]
    for k in INST_KEYS:  # a key missing from an older snapshot gets its default, never the previous instance's value
        cfg[k] = json.loads(json.dumps(snap[k] if k in snap else DEFAULT_CFG[k]))
    use_instance(name)


def instance_name_error(name, cfg):
    """Returns a problem description, or '' if the name is fine."""
    if not re.fullmatch(r"\w[\w .-]{0,31}", name):
        return "Use 1-32 letters, numbers, spaces, dots, dashes or underscores"
    if name.lower() in (n.lower() for n in cfg["instances"]):
        return "An instance with that name already exists"
    return ""


def modrinth_search(query, mc, loader, limit=25, kind="mod", any_version=False):
    """Search Modrinth for client-side mods (matching version + loader) or resource packs."""
    facets = [["project_type:" + kind]]
    if not any_version:
        facets.append(["versions:" + mc])
    if kind == "mod":
        facets.append(["categories:" + m for m in LOADERS.get(loader, LOADERS["fabric"])["mods"]])  # inner list = OR
    q = urllib.parse.urlencode({"query": query, "facets": json.dumps(facets), "limit": limit,
                                "index": "relevance" if query else "downloads"})
    hits = get_json("https://api.modrinth.com/v2/search?" + q).get("hits", [])
    return [h for h in hits if h.get("client_side") != "unsupported"]  # hide server-only mods


def installed_pack_slugs(cfg):
    d = GAME / "resourcepacks"
    return {s for s, fn in cfg.get("installed_packs", {}).items() if (d / fn).exists()}


def fmt_count(n):
    return "%.1fM" % (n / 1e6) if n >= 1e6 else ("%dk" % (n // 1000) if n >= 1000 else str(n))


def mod_hit_line(h, installed):
    mark = "✓" if h.get("slug") in installed or h.get("project_id") in installed else " "
    return "%s %-26.26s %6s  %s" % (mark, h.get("title", "?"), fmt_count(h.get("downloads", 0)),
                                    (h.get("description") or "")[:70])


def crash_summary(code, game_dir, since):
    """Short explanation after the game exits with an error."""
    lines = ["Game crashed (exit code %s)." % code]
    reports = sorted(glob.glob(str(game_dir / "crash-reports" / "*.txt")), key=os.path.getmtime)
    if reports and os.path.getmtime(reports[-1]) >= since - 5:
        try:
            desc = next((ln.strip() for ln in open(reports[-1], errors="replace") if ln.startswith("Description:")), "")
        except OSError:
            desc = ""
        if desc:
            lines.append(desc)
        lines.append("Crash report: " + reports[-1])
    else:
        lines.append("No crash report was written. Check the log above, or logs/latest.log in the game folder.")
    return lines


def http_get(url, headers=None, timeout=30):
    h = dict(UA)
    h.update(headers or {})
    with urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=timeout) as r:
        return r.read()


def get_json(url, headers=None):
    return json.loads(http_get(url, headers))


def post(url, data=None, jsn=None, headers=None):
    """POST form or JSON. Returns (status, json) and does not raise on HTTP errors."""
    h = dict(UA)
    h.update(headers or {})
    body = None
    if jsn is not None:
        body = json.dumps(jsn).encode()
        h["Content-Type"] = "application/json"
        h["Accept"] = "application/json"
    elif data is not None:
        body = urllib.parse.urlencode(data).encode()
        h["Content-Type"] = "application/x-www-form-urlencoded"
    try:
        with urllib.request.urlopen(urllib.request.Request(url, body, h), timeout=30) as r:
            return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read() or b"{}")
        except Exception:
            return e.code, {}


def sha1_file(p):
    h = hashlib.sha1()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def download(url, dest, sha1=None, retries=3):
    dest = Path(dest)
    if dest.exists():
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = Path(str(dest) + ".part")
    for i in range(retries):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=60) as r, open(tmp, "wb") as f:
                shutil.copyfileobj(r, f)
            if sha1 and sha1_file(tmp) != sha1:
                raise IOError("checksum mismatch for " + dest.name)
            tmp.replace(dest)
            return
        except Exception:
            if i == retries - 1:
                raise
            time.sleep(1.5)


# ───────────────────────── launch logic helpers ─────────────────────────

def _arch():
    m = platform.machine().lower()
    if m in ("aarch64", "arm64"):
        return "arm64"
    if m in ("x86_64", "amd64"):
        return "x86_64"
    return "x86"


ARCH = _arch()


def rule_ok(rules, features=None):
    """Mojang rule list: the last matching rule wins; no rules = allowed."""
    if not rules:
        return True
    features = features or {}
    allowed = False
    for r in rules:
        ok = True
        o = r.get("os")
        if o:
            if o.get("name") not in (None, "linux"):
                ok = False
            if "arch" in o and o["arch"] != ARCH:
                ok = False
        for k, v in (r.get("features") or {}).items():
            if bool(features.get(k, False)) != bool(v):
                ok = False
        if ok:
            allowed = r.get("action") == "allow"
    return allowed


def maven_path(name):
    parts = name.split("@")[0].split(":")
    g, a, v = parts[0].replace(".", "/"), parts[1], parts[2]
    cl = "-" + parts[3] if len(parts) > 3 else ""
    return "%s/%s/%s/%s-%s%s.jar" % (g, a, v, a, v, cl)


def offline_uuid(name):
    h = bytearray(hashlib.md5(("OfflinePlayer:" + name).encode()).digest())
    h[6] = (h[6] & 0x0F) | 0x30
    h[8] = (h[8] & 0x3F) | 0x80
    return uuid.UUID(bytes=bytes(h)).hex


def java_major(path):
    try:
        out = subprocess.run([path, "-version"], capture_output=True, text=True, timeout=20).stderr
    except Exception:
        return None
    m = re.search(r'version "(\d+)(?:\.(\d+))?', out)
    if not m:
        return None
    a = int(m.group(1))
    return int(m.group(2)) if a == 1 and m.group(2) else a


def find_java(required, configured=""):
    cands = [configured] if configured else []
    cands += sorted(glob.glob("/usr/lib/jvm/*/bin/java"))
    w = shutil.which("java")
    if w:
        cands.append(w)
    for c in cands:
        mj = java_major(c)
        if mj and mj >= required:
            return c
    raise RuntimeError(
        "Java %d or newer not found. Install it with:  sudo apt install openjdk-%d-jre" % (required, max(required, 17)))


def extract_natives(jar, dest, exclude):
    with zipfile.ZipFile(jar) as z:
        for n in z.namelist():
            if n.endswith("/") or any(n.startswith(e) for e in exclude):
                continue
            z.extract(n, dest)


# ───────────────────────── Microsoft login ─────────────────────────

MS_BASE = "https://login.microsoftonline.com/consumers/oauth2/v2.0"
MS_SCOPE = "XboxLive.signin offline_access"
XERR = {
    2148916233: "This Microsoft account has no Xbox profile. Sign in once at xbox.com to create one.",
    2148916238: "This is a child account. Add it to a Microsoft family group first.",
    2148916235: "Xbox Live is not available in your country.",
}


class MSAuth:
    def __init__(self, client_id):
        self.cid = client_id

    def device_start(self):
        st, d = post(MS_BASE + "/devicecode", data={"client_id": self.cid, "scope": MS_SCOPE})
        if st != 200:
            raise RuntimeError("Could not start login: " + str(d.get("error_description") or d))
        return d

    def device_poll(self, dc):
        end = time.time() + dc.get("expires_in", 900)
        wait = dc.get("interval", 5)
        while time.time() < end:
            time.sleep(wait)
            st, d = post(MS_BASE + "/token", data={
                "grant_type": "urn:ietf:params:oauth:grant-type:device_code",
                "client_id": self.cid, "device_code": dc["device_code"]})
            if st == 200:
                return d
            e = d.get("error")
            if e == "authorization_pending":
                continue
            if e == "slow_down":
                wait += 5
                continue
            raise RuntimeError(d.get("error_description") or e or "login failed")
        raise RuntimeError("Login timed out")

    def refresh(self, refresh_token):
        st, d = post(MS_BASE + "/token", data={
            "grant_type": "refresh_token", "client_id": self.cid,
            "refresh_token": refresh_token, "scope": MS_SCOPE})
        if st != 200:
            raise RuntimeError("Session expired, sign in again (%s)" % d.get("error"))
        return d

    def finish(self, tok):
        st, x = post("https://user.auth.xboxlive.com/user/authenticate", jsn={
            "Properties": {"AuthMethod": "RPS", "SiteName": "user.auth.xboxlive.com",
                           "RpsTicket": "d=" + tok["access_token"]},
            "RelyingParty": "http://auth.xboxlive.com", "TokenType": "JWT"})
        if st != 200:
            raise RuntimeError("Xbox login failed (%s)" % st)
        st, s = post("https://xsts.auth.xboxlive.com/xsts/authorize", jsn={
            "Properties": {"SandboxId": "RETAIL", "UserTokens": [x["Token"]]},
            "RelyingParty": "rp://api.minecraftservices.com/", "TokenType": "JWT"})
        if st != 200:
            raise RuntimeError(XERR.get(s.get("XErr"), "Xbox authorization failed (%s)" % s.get("XErr")))
        uhs = s["DisplayClaims"]["xui"][0]["uhs"]
        st, m = post("https://api.minecraftservices.com/authentication/login_with_xbox",
                     jsn={"identityToken": "XBL3.0 x=%s;%s" % (uhs, s["Token"])})
        if st != 200:
            raise RuntimeError("Minecraft login refused (%s). New Azure app IDs must be approved by Mojang first." % st)
        try:
            p = get_json("https://api.minecraftservices.com/minecraft/profile",
                         {"Authorization": "Bearer " + m["access_token"]})
        except urllib.error.HTTPError:
            raise RuntimeError("This Microsoft account does not own Minecraft: Java Edition.")
        return {"type": "ms", "name": p["name"], "uuid": p["id"], "mc_token": m["access_token"],
                "expires": time.time() + m.get("expires_in", 86400), "refresh": tok.get("refresh_token")}


def auth_for_launch(cfg, log):
    """Returns (name, uuid, access_token, user_type); refreshes Microsoft tokens when needed."""
    a = cfg["account"]
    if a.get("type") == "ms":
        if a.get("expires", 0) < time.time() + 300:
            log("Refreshing Microsoft login…")
            ms = MSAuth(cfg["ms_client_id"])
            a = ms.finish(ms.refresh(a["refresh"]))
            cfg["account"] = a
            save_cfg(cfg)
        return a["name"], a["uuid"], a["mc_token"], "msa"
    name = a.get("name") or "Player"
    return name, offline_uuid(name), "0", "legacy"


# ───────────────────────── game install + launch ─────────────────────────

class Core:
    def __init__(self, log=print, progress=lambda f, t: None):
        self.log = log
        self.progress = progress
        self._manifest = None

    def manifest(self):
        if not self._manifest:
            self._manifest = get_json(MANIFEST)
        return self._manifest

    def fetch_all(self, tasks, label):
        todo = [t for t in tasks if not Path(t[1]).exists()]
        if not todo:
            return
        self.log("Downloading %d %s…" % (len(todo), label))
        done = [0]
        lock = threading.Lock()

        def work(t):
            download(*t)
            with lock:
                done[0] += 1
                if done[0] % 8 == 0 or done[0] == len(todo):
                    self.progress(done[0] / len(todo), "%s %d/%d" % (label, done[0], len(todo)))

        with ThreadPoolExecutor(12) as ex:
            list(ex.map(work, todo))

    def load_version(self, vid):
        data = json.loads((MC / "versions" / vid / (vid + ".json")).read_text())
        parent = data.get("inheritsFrom")
        if not parent:
            data["_jar_id"] = vid
            return data
        p = self.load_version(parent)
        m = dict(p)
        for k, v in data.items():
            if k not in ("libraries", "arguments"):
                m[k] = v
        libs, seen = [], set()
        for lib in data.get("libraries", []) + p.get("libraries", []):
            parts = lib["name"].split(":")
            key = ":".join(parts[:2] + parts[3:])
            if key not in seen:
                seen.add(key)
                libs.append(lib)
        m["libraries"] = libs
        args = {"jvm": [], "game": []}
        for src in (p, data):
            for k in args:
                args[k] += src.get("arguments", {}).get(k, [])
        if args["jvm"] or args["game"]:
            m["arguments"] = args
        m["_jar_id"] = p["_jar_id"]
        return m

    def install(self, mc, loader):
        """Download everything needed; returns the version id to launch."""
        jpath = MC / "versions" / mc / (mc + ".json")
        if not jpath.exists():
            entry = next((v for v in self.manifest()["versions"] if v["id"] == mc), None)
            if not entry:
                raise RuntimeError("Unknown Minecraft version " + mc)
            download(entry["url"], jpath, entry.get("sha1"))
        launch = mc
        if loader in LOADERS:
            info = LOADERS[loader]
            try:
                loaders = get_json("%s/versions/loader/%s" % (info["meta"], mc))
                if not loaders:
                    raise RuntimeError("%s does not support %s yet" % (info["name"], mc))

                def stable(x):  # Fabric flags stable builds; Quilt only marks pre-releases in the name
                    ld = x["loader"]
                    return ld.get("stable", "-" not in ld["version"])

                pick = next((x for x in loaders if stable(x)), loaders[0])["loader"]["version"]
                prof = get_json("%s/versions/loader/%s/%s/profile/json" % (info["meta"], mc, pick))
                launch = prof["id"]
                pj = MC / "versions" / launch / (launch + ".json")
                pj.parent.mkdir(parents=True, exist_ok=True)
                if not pj.exists():
                    pj.write_text(json.dumps(prof))
            except urllib.error.URLError:
                have = sorted(glob.glob(str(MC / "versions" / (loader + "-loader-*-" + mc))))
                if not have:
                    raise
                launch = Path(have[-1]).name
                self.log("%s server unreachable, using installed %s" % (info["name"], launch))
        m = self.load_version(launch)

        # client jar
        jid = m["_jar_id"]
        cj = m["downloads"]["client"]
        self.fetch_all([(cj["url"], MC / "versions" / jid / (jid + ".jar"), cj.get("sha1"))], "game jar")

        # libraries
        tasks = []
        for lib in m["libraries"]:
            if not rule_ok(lib.get("rules")):
                continue
            dl = lib.get("downloads")
            if dl is None:
                rel = maven_path(lib["name"])
                tasks.append((lib.get("url", "https://libraries.minecraft.net/") + rel, MC / "libraries" / rel, lib.get("sha1")))
                continue
            art = dl.get("artifact")
            if art and art.get("url"):
                tasks.append((art["url"], MC / "libraries" / art["path"], art.get("sha1")))
            nat = lib.get("natives", {}).get("linux")
            if nat:
                c = dl.get("classifiers", {}).get(nat.replace("${arch}", "64"))
                if c:
                    tasks.append((c["url"], MC / "libraries" / c["path"], c.get("sha1")))
        self.fetch_all(tasks, "libraries")

        # assets
        ai = m["assetIndex"]
        ip = MC / "assets" / "indexes" / (ai["id"] + ".json")
        download(ai["url"], ip, ai.get("sha1"))
        objs = json.loads(ip.read_text())["objects"]
        hashes = {o["hash"] for o in objs.values()}
        self.fetch_all([("https://resources.download.minecraft.net/%s/%s" % (h[:2], h),
                         MC / "assets" / "objects" / h[:2] / h, h) for h in hashes], "assets")
        return launch

    def modrinth_install(self, key, mc, cfg, seen):
        """Install a Fabric/Quilt mod (and its required dependencies) from Modrinth."""
        if key in seen:
            return
        seen.add(key)
        wanted = LOADERS.get(cfg.get("loader"), LOADERS["fabric"])["mods"]
        q = urllib.parse.urlencode({"game_versions": json.dumps([mc]), "loaders": json.dumps(wanted)})
        try:
            vs = get_json("https://api.modrinth.com/v2/project/%s/version?%s" % (urllib.parse.quote(key), q))
        except urllib.error.HTTPError:
            vs = []
        if not vs:
            self.log("  %s: no %s build for %s yet, skipped" % (key, "/".join(wanted), mc))
            return
        v = next((x for x in vs if x.get("version_type") == "release"), vs[0])
        f = next((x for x in v["files"] if x.get("primary")), v["files"][0])
        for d in v.get("dependencies", []):
            if d.get("dependency_type") == "required" and d.get("project_id"):
                self.modrinth_install(d["project_id"], mc, cfg, seen)
        mods = GAME / "mods"
        mods.mkdir(parents=True, exist_ok=True)
        old = cfg["installed"].get(key)
        download(f["url"], mods / f["filename"], f["hashes"].get("sha1"))
        if old and old != f["filename"] and (mods / old).exists():
            (mods / old).unlink()
        cfg["installed"][key] = f["filename"]
        self.log("  installed " + f["filename"])

    def pack_install(self, slug, mc, any_version=False):
        """Download a resource pack from Modrinth into the active instance. Returns the file name or None."""
        url = "https://api.modrinth.com/v2/project/%s/version" % urllib.parse.quote(slug)
        if not any_version:
            url += "?" + urllib.parse.urlencode({"game_versions": json.dumps([mc])})
        try:
            vs = get_json(url)
        except urllib.error.HTTPError:
            vs = []
        if not vs:
            self.log("  %s: no build for %s" % (slug, "any version" if any_version else mc))
            return None
        v = next((x for x in vs if x.get("version_type") == "release"), vs[0])
        f = next((x for x in v["files"] if x.get("primary")), v["files"][0])
        name = Path(f["filename"]).name
        d = GAME / "resourcepacks"
        d.mkdir(parents=True, exist_ok=True)
        download(f["url"], d / name, f["hashes"].get("sha1"))
        return name

    def build_cmd(self, vid, cfg, auth):
        m = self.load_version(vid)
        jid = m["_jar_id"]
        sep = ":"
        cp, natives = [], MC / "versions" / vid / "natives"
        natives.mkdir(parents=True, exist_ok=True)
        for lib in m["libraries"]:
            if not rule_ok(lib.get("rules")):
                continue
            dl = lib.get("downloads")
            if dl is None:
                p = MC / "libraries" / maven_path(lib["name"])
            else:
                art = dl.get("artifact")
                p = MC / "libraries" / art["path"] if art and art.get("url") else None
                nat = lib.get("natives", {}).get("linux")
                if nat:
                    c = dl.get("classifiers", {}).get(nat.replace("${arch}", "64"))
                    if c:
                        extract_natives(MC / "libraries" / c["path"], natives,
                                        lib.get("extract", {}).get("exclude", []))
            if p and str(p) not in cp:
                cp.append(str(p))
        cp.append(str(MC / "versions" / jid / (jid + ".jar")))

        name, uid, token, utype = auth
        GAME.mkdir(parents=True, exist_ok=True)
        subs = {
            "auth_player_name": name, "auth_uuid": uid, "auth_access_token": token,
            "user_type": utype, "version_name": vid, "version_type": m.get("type", "release"),
            "game_directory": str(GAME), "assets_root": str(MC / "assets"),
            "assets_index_name": m["assetIndex"]["id"], "natives_directory": str(natives),
            "launcher_name": "Jinxed", "launcher_version": APP_VER, "classpath": sep.join(cp),
            "library_directory": str(MC / "libraries"), "classpath_separator": sep,
            "user_properties": "{}", "auth_session": token, "game_assets": str(MC / "assets"),
        }

        def sub(s):
            for k, v in subs.items():
                s = s.replace("${%s}" % k, v)
            return re.sub(r"\$\{[^}]+\}", "", s)

        def expand(items):
            out = []
            for it in items:
                if isinstance(it, str):
                    out.append(sub(it))
                elif rule_ok(it.get("rules")):
                    v = it["value"]
                    out += [sub(x) for x in ([v] if isinstance(v, str) else v)]
            return out

        if "arguments" in m:
            jvm, game = expand(m["arguments"]["jvm"]), expand(m["arguments"]["game"])
        else:  # pre-1.13 versions
            jvm = ["-Djava.library.path=" + str(natives), "-cp", sep.join(cp)]
            game = sub(m["minecraftArguments"]).split()

        required = m.get("javaVersion", {}).get("majorVersion", 8)
        java = find_java(required, cfg.get("java", ""))
        jv = java_major(java) or required
        extra = (["-Xmx%dM" % cfg["ram"], "-Xms%dM" % max(512, cfg["ram"] // 2)]
                 + jvm_flags(cfg.get("profile", "Balanced"), jv) + shlex.split(cfg.get("jvm_args", "")))
        cmd = [java] + extra + jvm + [m["mainClass"]] + game
        if cfg.get("gamemode") and shutil.which("gamemoderun"):
            cmd = ["gamemoderun"] + cmd
        return cmd


# ───────────────────────── custom widgets ─────────────────────────

def rrect(c, x1, y1, x2, y2, r, **kw):
    r = max(1, min(r, (x2 - x1) / 2, (y2 - y1) / 2))
    pts = [x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r, x2, y2 - r, x2, y2, x2 - r, y2,
           x1 + r, y2, x1, y2, x1, y2 - r, x1, y1 + r, x1, y1]
    return c.create_polygon(pts, smooth=True, **kw)


class Pill(tk.Canvas):
    def __init__(self, master, T, text, command, bg=None, active=False, filled=False,
                 height=34, width=None, anchor="center"):
        super().__init__(master, height=height, width=width or 10, bg=bg or T["bg"],
                         highlightthickness=0, cursor="hand2")
        self.T, self.text, self.command = T, text, command
        self.active, self.filled, self.hover, self.anc = active, filled, False, anchor
        self.bind("<Configure>", lambda e: self.draw())
        self.bind("<Enter>", lambda e: self._h(True))
        self.bind("<Leave>", lambda e: self._h(False))
        self.bind("<Button-1>", lambda e: self.command())

    def _h(self, v):
        self.hover = v
        self.draw()

    def draw(self):
        self.delete("all")
        w, h, T = self.winfo_width(), self.winfo_height(), self.T
        if w < 8:
            return
        lit = self.active or self.hover
        fill = T["accent"] if self.filled else (T["card"] if lit else self.cget("bg"))
        rrect(self, 2, 2, w - 3, h - 3, h / 2, fill=fill, outline=T["accent"] if lit or self.filled else T["line"],
              width=2 if self.active else 1)
        col = "#ffffff" if self.filled else (T["accent"] if self.active else T["text"])
        if self.anc == "w":
            self.create_text(18, h / 2, text=self.text, fill=col, font=(FONT, 10), anchor="w")
        else:
            self.create_text(w / 2, h / 2, text=self.text, fill=col, font=(FONT, 10))


class Switch(tk.Canvas):
    def __init__(self, master, T, value, command):
        super().__init__(master, width=48, height=24, bg=T["bg"], highlightthickness=0, cursor="hand2")
        self.T, self.value, self.command = T, value, command
        self.bind("<Button-1>", self._click)
        self.draw()

    def _click(self, e):
        self.value = not self.value
        self.draw()
        self.command(self.value)

    def draw(self):
        self.delete("all")
        T = self.T
        rrect(self, 2, 2, 46, 22, 10, fill=T["accent"] if self.value else T["card"], outline=T["accent"] if self.value else T["line"])
        x = 35 if self.value else 13
        self.create_oval(x - 7, 5, x + 7, 19, fill="#f0e8ea", outline="")


class Bar(tk.Canvas):
    def __init__(self, master, T):
        super().__init__(master, height=12, bg=T["bg"], highlightthickness=0)
        self.T, self.f = T, 0.0
        self.bind("<Configure>", lambda e: self.draw())

    def set(self, f):
        self.f = max(0.0, min(1.0, f))
        self.draw()

    def draw(self):
        self.delete("all")
        w = self.winfo_width()
        if w < 8:
            return
        T = self.T
        rrect(self, 1, 2, w - 1, 10, 4, fill=T["card"], outline=T["line"])
        if self.f > 0.01:
            rrect(self, 1, 2, 1 + (w - 2) * self.f, 10, 4, fill=T["accent"], outline="")


class HueBar(tk.Canvas):
    """Rainbow strip: click or drag to choose the accent hue."""
    def __init__(self, master, T, hue, on_drag, on_commit):
        super().__init__(master, height=36, bg=T["bg"], highlightthickness=0, cursor="hand2")
        self.hue, self.on_drag, self.on_commit = hue, on_drag, on_commit
        self.bind("<Configure>", lambda e: self.draw())
        self.bind("<Button-1>", self._set)
        self.bind("<B1-Motion>", self._set)
        self.bind("<ButtonRelease-1>", lambda e: self.on_commit(self.hue))

    def _set(self, e):
        w = max(1, self.winfo_width())
        self.hue = int(max(0, min(359, e.x / w * 360)))
        self.draw()
        self.on_drag(self.hue)

    def draw(self):
        self.delete("all")
        w = self.winfo_width()
        if w < 20:
            return
        n = 90
        for i in range(n):
            self.create_rectangle(i * w / n, 10, (i + 1) * w / n + 1, 26, outline="", fill=palette(i * 360 / n)["accent"])
        x = self.hue / 360 * w
        self.create_oval(x - 9, 9, x + 9, 27, outline="#ffffff", width=2, fill=palette(self.hue)["accent"])


# ───────────────────────── skins ─────────────────────────
# A skin is a 64x64 grid. Each pixel is (r, g, b, a). PNG is read and written here (standard library only).

SKIN_API = "https://api.minecraftservices.com/minecraft/profile/skins"


def skin_parts(slim):
    """(name, inner x, y, outer x, y, width, height, preview x, y) for the front of each body part."""
    arm = 3 if slim else 4
    return [("head", 8, 8, 40, 8, 8, 8, 4, 0),
            ("body", 20, 20, 20, 36, 8, 12, 4, 8),
            ("right arm", 44, 20, 44, 36, arm, 12, 4 - arm, 8),
            ("left arm", 36, 52, 52, 52, arm, 12, 12, 8),
            ("right leg", 4, 20, 4, 36, 4, 12, 4, 20),
            ("left leg", 20, 52, 4, 52, 4, 12, 8, 20)]


def blank_skin():
    px = [[(0, 0, 0, 0)] * 64 for _ in range(64)]

    def box(x, y, w, h, col):
        for j in range(y, y + h):
            for i in range(x, x + w):
                px[j][i] = col

    skin, shirt, pants = (198, 140, 100, 255), (60, 110, 170, 255), (50, 50, 80, 255)
    box(8, 0, 16, 8, skin), box(0, 8, 32, 8, skin)                                    # head
    for x, y, col in ((16, 16, shirt), (40, 16, skin), (32, 48, skin), (0, 16, pants), (16, 48, pants)):
        w = 24 if x == 16 and y == 16 else 16
        box(x + 4, y, w - 8, 4, col), box(x, y + 4, w, 12, col)
    box(10, 12, 2, 1, (60, 40, 120, 255)), box(12 + 2, 12, 2, 1, (60, 40, 120, 255))   # eyes
    return px


def png_read(data, cape=False):
    """Returns the pixels of a 64x64 or old-style 64x32 skin PNG."""
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("that is not a PNG file")
    pos, idat, plte, trns, head = 8, b"", b"", b"", None
    while pos + 8 <= len(data):
        n = int.from_bytes(data[pos:pos + 4], "big")
        kind, body = data[pos + 4:pos + 8], data[pos + 8:pos + 8 + n]
        pos += n + 12
        if kind == b"IHDR":
            head = body
        elif kind == b"PLTE":
            plte = body
        elif kind == b"tRNS":
            trns = body
        elif kind == b"IDAT":
            idat += body
        elif kind == b"IEND":
            break
    if not head:
        raise ValueError("the PNG is damaged")
    w, h = int.from_bytes(head[:4], "big"), int.from_bytes(head[4:8], "big")
    depth, ctype, lace = head[8], head[9], head[12]
    if w != 64 or h not in (32, 64):
        raise ValueError("a skin must be 64x64 (or 64x32), this one is %dx%d" % (w, h))
    if cape and h != 32:
        raise ValueError("a cape must be 64x32")
    if lace or (depth != 8 and ctype != 3 and not (ctype == 0 and depth < 8)):
        raise ValueError("this kind of PNG is not supported, save it as a normal 8-bit PNG")
    ch = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[ctype]
    stride, bpp = (w * ch * depth + 7) // 8, max(1, ch * depth // 8)
    raw, prev, rows = zlib.decompress(idat), bytearray(stride), []
    for y in range(h):
        start = y * (stride + 1)
        f, line = raw[start], bytearray(raw[start + 1:start + 1 + stride])
        for i in range(stride):
            a = line[i - bpp] if i >= bpp else 0
            b, c = prev[i], prev[i - bpp] if i >= bpp else 0
            if f == 1:
                line[i] = (line[i] + a) & 255
            elif f == 2:
                line[i] = (line[i] + b) & 255
            elif f == 3:
                line[i] = (line[i] + (a + b) // 2) & 255
            elif f == 4:
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                line[i] = (line[i] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
        prev = line
        if depth < 8:
            vals = [(line[x * depth // 8] >> (8 - depth - x * depth % 8)) & ((1 << depth) - 1) for x in range(w)]
        else:
            vals = line
        row = []
        for x in range(w):
            v = vals[x * ch:x * ch + ch]
            if ctype == 6:
                row.append(tuple(v))
            elif ctype == 2:
                clear = len(trns) == 6 and tuple(v) == (trns[1], trns[3], trns[5])
                row.append((v[0], v[1], v[2], 0 if clear else 255))
            elif ctype == 4:
                row.append((v[0], v[0], v[0], v[1]))
            elif ctype == 0:
                g = v[0] * 255 // ((1 << depth) - 1)
                clear = len(trns) == 2 and v[0] == trns[1]
                row.append((g, g, g, 0 if clear else 255))
            else:
                k = v[0]
                row.append((plte[3 * k], plte[3 * k + 1], plte[3 * k + 2], trns[k] if k < len(trns) else 255))
        rows.append(row)
    if h == 32 and not cape:   # old format: the left arm and leg mirror the right ones
        rows += [[(0, 0, 0, 0)] * 64 for _ in range(32)]
        for sx, sy, dx, dy in ((0, 16, 16, 48), (40, 16, 32, 48)):
            for bx, by, bw, bh, tx in ((4, 0, 4, 4, 4), (8, 0, 4, 4, 8), (0, 4, 4, 12, 8),
                                      (4, 4, 4, 12, 4), (8, 4, 4, 12, 0), (12, 4, 4, 12, 12)):
                for j in range(bh):
                    for i in range(bw):
                        rows[dy + by + j][dx + tx + i] = rows[sy + by + j][sx + bx + bw - 1 - i]
    return rows


def png_write(px):
    def chunk(kind, body):
        return len(body).to_bytes(4, "big") + kind + body + zlib.crc32(kind + body).to_bytes(4, "big")

    raw = b"".join(b"\0" + bytes(v for p in row for v in p) for row in px)
    head = (64).to_bytes(4, "big") + len(px).to_bytes(4, "big") + bytes([8, 6, 0, 0, 0])
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", head) + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b"")


def flood_fill(px, x, y, col):
    old = px[y][x]
    if old == col:
        return []
    done, todo = [], [(x, y)]
    while todo:
        i, j = todo.pop()
        if 0 <= i < 64 and 0 <= j < len(px) and px[j][i] == old:
            px[j][i] = col
            done.append((i, j))
            todo += [(i + 1, j), (i - 1, j), (i, j + 1), (i, j - 1)]
    return done


CAPE_API = "https://api.minecraftservices.com/minecraft/profile/capes/active"


def account_capes(token):
    p = get_json("https://api.minecraftservices.com/minecraft/profile", {"Authorization": "Bearer " + token})
    return p.get("capes", [])


def set_cape(token, cape_id):
    """Shows the given cape on the account, or hides it when cape_id is None. Returns the new cape list."""
    h = dict(UA)
    h["Authorization"] = "Bearer " + token
    body = None
    if cape_id:
        h["Content-Type"] = "application/json"
        body = json.dumps({"capeId": cape_id}).encode()
    req = urllib.request.Request(CAPE_API, body, h, method="PUT" if cape_id else "DELETE")
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            r.read()
    except urllib.error.HTTPError as e:
        raise RuntimeError("Mojang refused the change (HTTP %d). Try signing in again." % e.code)
    return account_capes(token)


def upload_skin(token, png, slim):
    mark = uuid.uuid4().hex
    body = (("--%s\r\nContent-Disposition: form-data; name=\"variant\"\r\n\r\n%s\r\n" % (mark, "slim" if slim else "classic"))
            + ("--%s\r\nContent-Disposition: form-data; name=\"file\"; filename=\"skin.png\"\r\n"
               "Content-Type: image/png\r\n\r\n" % mark)).encode() + png + ("\r\n--%s--\r\n" % mark).encode()
    h = dict(UA)
    h.update({"Authorization": "Bearer " + token, "Content-Type": "multipart/form-data; boundary=" + mark})
    try:
        with urllib.request.urlopen(urllib.request.Request(SKIN_API, body, h), timeout=30) as r:
            r.read()
    except urllib.error.HTTPError as e:
        raise RuntimeError("Mojang refused the upload (HTTP %d). Try signing in again." % e.code)


def current_skin(token):
    """Returns (png bytes, slim) for the signed-in account."""
    p = get_json("https://api.minecraftservices.com/minecraft/profile", {"Authorization": "Bearer " + token})
    for s in p.get("skins", []):
        if s.get("state") == "ACTIVE":
            return http_get(s["url"].replace("http://", "https://", 1)), s.get("variant") == "SLIM"
    raise RuntimeError("this account has no custom skin yet")


# ───────────────────────── application ─────────────────────────

class App:
    PAGES = ["Play", "Instances", "Optimize", "Mods", "Packs", "Account", "Skin", "Appearance", "Bedrock", "Settings"]
    mod_hits, mod_query = [], ""   # last Modrinth searches, kept while you switch pages
    pack_hits, pack_query = [], ""
    _built_hue = None   # accent hue the sidebar/theme was last built with

    def __init__(self):
        first_run = not CFG.exists()
        self.cfg = load_cfg()
        if first_run:
            self.cfg["ram"] = recommended_ram(self.cfg["profile"])
        ensure_instances(self.cfg)
        use_instance(self.cfg["instance"])
        self.root = tk.Tk(className="Jinxed")
        try:
            self.icon = tk.PhotoImage(file=str(ensure_icon()))
            self.root.iconphoto(True, self.icon)
            self.logo = self.icon
        except Exception:
            self.icon = self.logo = None
        self.root.title("Jinxed Launcher")
        self.root.geometry("960x700")
        self.root.minsize(820, 600)
        self.q = queue.Queue()
        self.core = Core(log=lambda s: self.q.put(("log", s)),
                         progress=lambda f, t: self.q.put(("prog", (f, t))))
        self.page, self.busy, self.versions = "Play", False, []
        self.log_lines, self.prog, self.status_text = [], (0.0, ""), ""
        self.logbox = self.bar = self.status_lbl = self.acct_lbl = None
        self.leave_missing_instance()
        self.build()
        self.root.after(60, self.pump)
        threading.Thread(target=self.load_versions, daemon=True).start()

    # ── plumbing
    def pump(self):
        try:
            while True:
                k, v = self.q.get_nowait()
                try:
                    if k == "log":
                        self.add_log(v)
                    elif k == "prog":
                        self.prog = v
                        self.update_prog()
                    elif k == "call":
                        v()
                except Exception as e:
                    self.add_log("UI error: %r" % e)
        except queue.Empty:
            pass
        self.root.after(60, self.pump)

    def add_log(self, s):
        self.log_lines.append(s)
        if (self.page != "Play" or (self.cfg.get("hide_logs") and s.startswith("ERROR"))) and self.status_lbl:
            try:
                self.status_lbl.configure(text=s[:110])
            except tk.TclError:
                self.status_lbl = None
        del self.log_lines[:-500]
        if self.logbox:
            try:
                self.logbox.configure(state="normal")
                self.logbox.insert("end", s + "\n")
                self.logbox.see("end")
                self.logbox.configure(state="disabled")
            except tk.TclError:
                self.logbox = None

    def update_prog(self):
        f, t = self.prog
        try:
            if self.bar:
                self.bar.set(f)
            if self.status_lbl:
                self.status_lbl.configure(text=t)
        except tk.TclError:
            pass

    def set_cfg(self, k, v):
        if k in ("version", "loader"):
            self.mod_hits, self.pack_hits = [], []  # old results were for another version/loader
        self.cfg[k] = v
        save_cfg(self.cfg)

    def leave_missing_instance(self):
        name = self.cfg["instance"]
        if self.busy or not instance_missing(name):
            return False
        self.core.log("Can't find the folder for %s (%s). Switched to Default. Reconnect the drive or move the "
                      "folder back, then select it again." % (name, instance_dir(name)))
        switch_instance(self.cfg, "Default")
        self.mod_hits, self.pack_hits = [], []
        save_cfg(self.cfg)
        return True

    def show(self, page):
        self.leave_missing_instance()
        self.page = page
        if page != "Account":
            self.show_id = False
        if self._built_hue != self.cfg["hue"]:
            self.build()          # colours changed: everything has to be redrawn
        else:
            self.swap_content()   # normal case: keep the sidebar, replace only the page

    def swap_content(self):
        """Replace the page without ever showing an empty or half-drawn window.

        The new page is laid out and drawn off-screen first, so putting it in place is a single move
        and the old page is only destroyed afterwards.
        """
        old = self.content
        self.logbox = self.bar = self.status_lbl = self.acct_lbl = None
        new = tk.Frame(self.holder, bg=self.T["bg"])
        try:
            getattr(self, "page_" + self.page.lower())(new)
            new.place(x=-10000, y=0, relwidth=1, relheight=1)   # same size as the page, but out of sight
            self.root.update_idletasks()                         # work out the layout
            self._draw_all(new)                                  # draw buttons/bars now, not on a later event
            self.root.update_idletasks()
        except Exception:
            new.destroy()
            raise
        new.place_configure(x=0)                                 # the actual swap
        self.content = new
        for n, pill in self.nav.items():
            if pill.active != (n == self.page):
                pill.active = n == self.page
                pill.draw()
        self.root.after_idle(lambda: self._destroy(old))         # cleanup costs time: do it after the swap

    @staticmethod
    def _destroy(w):
        try:
            w.destroy()
        except tk.TclError:
            pass

    def _draw_all(self, w):
        for c in w.winfo_children():
            if isinstance(c, (Pill, Bar, HueBar)):
                c.draw()
            self._draw_all(c)

    def load_versions(self):
        try:
            vs = self.core.manifest()["versions"]
        except Exception as e:
            vs = []
            self.core.log("Could not fetch the version list (offline?): %s" % e)
        self.q.put(("call", lambda: self.set_versions(vs)))

    def set_versions(self, vs):
        self.versions = vs
        if self.page == "Play":
            self.show("Play")

    def version_ids(self):
        ids = [v["id"] for v in self.versions if self.cfg["snapshots"] or v["type"] == "release"]
        if not ids:
            ids = sorted((p.name for p in (MC / "versions").glob("*") if p.name[0].isdigit()), reverse=True)
        return ids

    # ── layout
    def build(self):
        for w in self.root.winfo_children():
            w.destroy()
        self.logbox = self.bar = self.status_lbl = self.acct_lbl = None
        T = self.T = palette(self.cfg["hue"])
        self._built_hue = self.cfg["hue"]
        self.root.configure(bg=T["bg"])
        st = ttk.Style()
        st.theme_use("clam")
        st.configure("T.TCombobox", fieldbackground=T["card"], background=T["card"], foreground=T["text"],
                     arrowcolor=T["accent"], bordercolor=T["line"], lightcolor=T["card"], darkcolor=T["card"],
                     selectbackground=T["card"], selectforeground=T["text"])
        st.map("T.TCombobox", fieldbackground=[("readonly", T["card"])], foreground=[("readonly", T["text"])],
               selectbackground=[("readonly", T["card"])], selectforeground=[("readonly", T["text"])])
        self.root.option_add("*TCombobox*Listbox.background", T["card"])
        self.root.option_add("*TCombobox*Listbox.foreground", T["text"])
        self.root.option_add("*TCombobox*Listbox.selectBackground", T["accent"])
        self.root.option_add("*TCombobox*Listbox.selectForeground", "#ffffff")

        side = tk.Frame(self.root, bg=T["panel"], highlightbackground=T["line"], highlightthickness=1, width=210)
        side.pack(side="left", fill="y", padx=(12, 6), pady=12)
        side.pack_propagate(False)
        if self.logo:
            tk.Label(side, image=self.logo, bg=T["panel"]).pack(anchor="w", padx=18, pady=(16, 0))
        tk.Label(side, text="J I N X E D", bg=T["panel"], fg=T["accent"], font=(FONT, 13, "bold")).pack(anchor="w", padx=18, pady=(6, 0))
        tk.Label(side, text="LAUNCHER  v" + APP_VER, bg=T["panel"], fg=T["text"], font=(FONT, 11)).pack(anchor="w", padx=18, pady=(0, 12))
        self.nav = {}
        for n in self.PAGES:
            self.nav[n] = Pill(side, T, n, lambda n=n: self.show(n), bg=T["panel"], active=(n == self.page), anchor="w")
            self.nav[n].pack(fill="x", padx=12, pady=3)
        tk.Label(side, text="Dark  |  accent hue %d" % self.cfg["hue"], bg=T["panel"], fg=T["dim"], font=(FONT, 9)).pack(side="bottom", anchor="w", padx=18, pady=(0, 16))

        self.holder = tk.Frame(self.root, bg=T["bg"])
        self.holder.pack(side="left", fill="both", expand=True, padx=(6, 16), pady=14)
        self.content = tk.Frame(self.holder, bg=T["bg"])
        self.content.place(x=0, y=0, relwidth=1, relheight=1)
        getattr(self, "page_" + self.page.lower())(self.content)

    def header(self, p, title, sub):
        f = tk.Frame(p, bg=self.T["bg"])
        f.pack(fill="x", pady=(0, 10))
        tk.Label(f, text=title, bg=self.T["bg"], fg=self.T["accent"], font=(FONT, 14, "bold")).pack(side="left")
        tk.Label(f, text="  " + sub, bg=self.T["bg"], fg=self.T["dim"], font=(FONT, 10)).pack(side="left")

    def row(self, p, label):
        f = tk.Frame(p, bg=self.T["bg"])
        f.pack(fill="x", pady=5)
        tk.Label(f, text=label, bg=self.T["bg"], fg=self.T["text"], font=(FONT, 10)).pack(side="left")
        return f

    def entry(self, p, value, width=34):
        T = self.T
        e = tk.Entry(p, width=width, bg=T["card"], fg=T["text"], insertbackground=T["accent"], relief="flat",
                     highlightthickness=1, highlightbackground=T["line"], highlightcolor=T["accent"], font=(FONT, 10))
        e.insert(0, value)
        return e

    # ── pages
    def page_play(self, p):
        T = self.T
        self.header(p, "Play", "launch the game")
        tk.Label(p, text="Profile: %s  |  %d MB  |  %s" % (self.cfg["profile"], self.cfg["ram"], self.cfg["loader"].title()),
                 bg=T["bg"], fg=T["dim"], font=(FONT, 9), anchor="w").pack(fill="x", pady=(0, 4))
        a = self.cfg["account"]
        tk.Label(p, text="Account: %s (%s)  |  Instance: %s" % (
                     a.get("name", "Player"), "Microsoft" if a.get("type") == "ms" else "Offline", self.cfg["instance"]),
                 bg=T["bg"], fg=T["dim"], font=(FONT, 9), anchor="w").pack(fill="x", pady=(0, 4))
        r = self.row(p, "Instance")
        ivar = tk.StringVar(value=self.cfg["instance"])
        ib = ttk.Combobox(r, textvariable=ivar, values=instance_names(self.cfg), width=20, style="T.TCombobox",
                          state="disabled" if self.busy else "readonly")
        ib.pack(side="right")
        ib.bind("<<ComboboxSelected>>", lambda e: self.pick_instance(ivar.get()))
        ids = self.version_ids()
        cur = self.cfg["version"] if self.cfg["version"] in ids else (ids[0] if ids else self.cfg["version"])
        self.cfg["version"] = cur
        r = self.row(p, "Version")
        var = tk.StringVar(value=cur)
        cb = ttk.Combobox(r, textvariable=var, values=ids, state="readonly", width=20, style="T.TCombobox")
        cb.pack(side="right")
        cb.bind("<<ComboboxSelected>>", lambda e: self.set_cfg("version", var.get()))

        r = self.row(p, "Loader")
        for name, key in (("Fabric", "fabric"), ("Quilt", "quilt"), ("Vanilla", "vanilla")):
            Pill(r, T, name, lambda k=key: (self.set_cfg("loader", k), self.show("Play")),
                 active=self.cfg["loader"] == key, width=100, height=30).pack(side="right", padx=(6, 0))

        r = self.row(p, "Show snapshots")
        Switch(r, T, self.cfg["snapshots"], lambda v: (self.set_cfg("snapshots", v), self.show("Play"))).pack(side="right")

        Pill(p, T, "WORKING…" if self.busy else "PLAY", self.play, filled=True, height=44).pack(fill="x", pady=(14, 8))
        self.bar = Bar(p, T)
        self.bar.pack(fill="x")
        self.status_lbl = tk.Label(p, text=self.prog[1], bg=T["bg"], fg=T["dim"], font=(FONT, 9), anchor="w")
        self.status_lbl.pack(fill="x", pady=(2, 6))
        self.bar.after(50, lambda: self.bar.set(self.prog[0]))
        bt = tk.Frame(p, bg=T["bg"])
        bt.pack(fill="x", pady=(0, 6))
        for text, cmd in (("Copy log", self.copy_log), ("Open logs folder", lambda: self.open_path(GAME / "logs"))):
            Pill(bt, T, text, cmd, height=30).pack(side="left", fill="x", expand=True, padx=3)
        buttons = load_html_buttons()
        sel = self.cfg.get("html_sel", 0)
        sel = sel if sel in (0, 1, 2) else 0
        tg = tk.Frame(p, bg=T["bg"])
        tg.pack(fill="x", pady=(0, 4))
        for i, b in enumerate(buttons):
            Pill(tg, T, b["name"], lambda i=i: (self.set_cfg("html_sel", i), self.show("Play")),
                 active=i == sel, height=30).pack(side="left", fill="x", expand=True, padx=3)
        hr = tk.Frame(p, bg=T["bg"])
        hr.pack(fill="x", pady=(0, 6))
        if HTML_EDITABLE:
            Pill(hr, T, "Edit", lambda: self.html_window(sel), height=34, width=90).pack(side="right", padx=3)
        Pill(hr, T, "Open " + buttons[sel]["name"], lambda: self.run_html(sel), height=34).pack(
            side="left", fill="x", expand=True, padx=3)
        hide = self.cfg.get("hide_logs", False)
        hd = tk.Label(p, text="▸ Logs (click to show)" if hide else "▾ Logs (click to collapse)", bg=T["bg"],
                      fg=T["accent"], font=(FONT, 10), cursor="hand2", anchor="w")
        hd.pack(fill="x", pady=(2, 2))
        hd.bind("<Button-1>", lambda e: (self.set_cfg("hide_logs", not hide), self.show("Play")))
        if hide:
            return
        self.logbox = tk.Text(p, bg=T["card"], fg=T["dim"], relief="flat", font=(FONT, 9), wrap="word",
                              highlightthickness=1, highlightbackground=T["line"], state="normal", height=8)
        self.logbox.pack(fill="both", expand=True)
        self.logbox.insert("end", "\n".join(self.log_lines) + ("\n" if self.log_lines else ""))
        self.logbox.see("end")
        self.logbox.configure(state="disabled")

    def copy_log(self):
        self.root.clipboard_clear()
        self.root.clipboard_append("\n".join(self.log_lines))
        self.root.update()
        self.core.log("Log copied to clipboard")

    def pick_instance(self, name):
        if self.busy or name == self.cfg["instance"] or name not in self.cfg["instances"]:
            return
        if instance_missing(name):
            self.core.log("Can't find the folder for %s: %s" % (name, instance_dir(name)))
            return
        switch_instance(self.cfg, name)
        self.mod_hits, self.pack_hits = [], []
        save_cfg(self.cfg)
        self.show(self.page)

    def page_instances(self, p):
        T = self.T
        self.header(p, "Instances", "separate versions, mods and saves")
        names = instance_names(self.cfg)
        active = self.cfg["instance"]
        box = tk.Listbox(p, bg=T["card"], fg=T["text"], selectbackground=T["accent"], selectforeground="#ffffff",
                         relief="flat", highlightthickness=1, highlightbackground=T["line"], font=(FONT, 10),
                         activestyle="none", selectmode="browse", exportselection=False)
        box.pack(fill="both", expand=True)
        for n in names:
            d = self.cfg if n == active else self.cfg["instances"].get(n, {})
            box.insert("end", "%s %s    %s, %s" % ("●" if n == active else " ", n, d.get("version", "?"),
                                                  str(d.get("loader", "?")).title())
                       + ("    %s%s" % (instance_dir(n), "  (missing)" if instance_missing(n) else "")
                          if n in INSTANCE_PATHS else ""))
        box.selection_set(names.index(active))

        def chosen():
            sel = box.curselection()
            return names[sel[0]] if sel else None

        bt = tk.Frame(p, bg=T["bg"])
        bt.pack(fill="x", pady=(10, 4))
        for text, cmd, fill in (("Use selected", lambda: chosen() and self.pick_instance(chosen()), True),
                                ("Delete", lambda: self.delete_instance(chosen()), False),
                                ("Open folder", lambda: chosen() and not instance_missing(chosen())
                                 and self.open_path(instance_dir(chosen())), False)):
            Pill(bt, T, text, cmd, height=32, filled=fill).pack(side="left", fill="x", expand=True, padx=3)
        r = self.row(p, "New instance")
        Pill(r, T, "Create", lambda: self.create_instance(en.get()), width=80, height=30).pack(side="right")
        en = self.entry(r, "", 24)
        en.pack(side="right", padx=8, ipady=4)
        tk.Label(p, text="A new instance starts with your current version and loader but its own empty mods\n"
                         "folder and worlds. Memory and JVM settings are kept per instance too.",
                 bg=T["bg"], fg=T["dim"], font=(FONT, 9), anchor="w", justify="left").pack(fill="x")
        self.status_lbl = tk.Label(p, text="", bg=T["bg"], fg=T["dim"], font=(FONT, 9), anchor="w")
        self.status_lbl.pack(fill="x", pady=(4, 0))

    def ask_instance_folder(self, name):
        """A 'save as' window. Uses the desktop's own file picker when there is one. '' means cancelled."""
        start = str(drives_dir() / name)
        title = "Choose where this instance will live"
        if shutil.which("zenity"):
            cmd = ["zenity", "--file-selection", "--save", "--title=" + title, "--filename=" + start]
        elif shutil.which("kdialog"):
            cmd = ["kdialog", "--title", title, "--getsavefilename", start]
        else:
            return filedialog.asksaveasfilename(title=title, initialdir=os.path.dirname(start), initialfile=name) or ""
        self.busy = True   # keeps other actions out while the picker is open
        try:
            env = dict(os.environ)
            if getattr(sys, "frozen", False):   # don't hand the program's bundled libraries to the system picker
                orig = env.pop("LD_LIBRARY_PATH_ORIG", None)
                env.pop("LD_LIBRARY_PATH", None)
                if orig is not None:
                    env["LD_LIBRARY_PATH"] = orig
            proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, env=env)
            while proc.poll() is None:
                self.root.update()   # keep the launcher window redrawing
                time.sleep(0.05)
            if proc.returncode in (0, 1):   # 1 means cancelled
                return proc.stdout.read().rstrip("\n")
            self.core.log("The system file picker failed, using the built-in one")
            return filedialog.asksaveasfilename(title=title, initialdir=os.path.dirname(start), initialfile=name) or ""
        finally:
            self.busy = False

    def create_instance(self, name):
        name = name.strip()
        if self.busy:
            self.core.log("Wait for the current task to finish first")
            return
        err = instance_name_error(name, self.cfg)
        if not err:
            chosen = self.ask_instance_folder(name)
            if not chosen:
                return   # cancelled
            folder, err = new_instance_dir(chosen, self.cfg)
        if not err:
            try:
                folder.mkdir(parents=True, exist_ok=True)
                if folder != INSTANCES.resolve() / name:
                    (folder / MARKER).write_text(name + "\n")
            except OSError as e:
                err = "Could not create the instance folder: %s" % e
        if err:
            self.core.log(err)
            if self.status_lbl:
                self.status_lbl.config(text=err)
            return
        if folder != INSTANCES.resolve() / name:
            self.cfg["instance_paths"][name] = str(folder)
        else:
            self.cfg["instance_paths"].pop(name, None)
        ensure_instances(self.cfg)
        self.cfg["instances"][name] = {"version": self.cfg["version"], "loader": self.cfg["loader"], "installed": {},
                                       "installed_packs": {}, "ram": self.cfg["ram"], "jvm_args": "", "profile": self.cfg["profile"]}
        switch_instance(self.cfg, name)
        self.mod_hits, self.pack_hits = [], []
        save_cfg(self.cfg)
        self.show("Instances")
        self.core.log("Created and switched to instance " + name)

    def delete_instance(self, name):
        if not name:
            return
        if self.busy:
            self.core.log("Wait for the current task to finish first")
            return
        if name == "Default":
            self.core.log("The Default instance cannot be deleted")
            return
        if name == self.cfg["instance"]:
            self.core.log("Switch to another instance before deleting this one")
            return
        d, custom = instance_dir(name), name in INSTANCE_PATHS
        if instance_missing(name):
            question = "Remove '%s' from the list? Its folder can't be found, so no files will be deleted:\n%s" % (name, d)
        else:
            question = ("Delete '%s' and everything in it (worlds, mods, settings)?\n\n%s\n\n"
                        "This cannot be undone." % (name, d))
        if not messagebox.askyesno("Delete instance", question):
            return
        msg = "Deleted instance " + name
        try:
            ours = (d / MARKER).is_file() if custom else d.resolve().parent == INSTANCES.resolve()
            if d.exists() and ours:
                shutil.rmtree(d)
            self.cfg["instances"].pop(name, None)
            self.cfg["instance_paths"].pop(name, None)
            ensure_instances(self.cfg)
            save_cfg(self.cfg)
        except Exception as e:
            msg = "Could not delete %s: %s" % (name, e)
        self.show("Instances")
        self.core.log(msg)

    def mods_dir(self):
        d = GAME / "mods"
        d.mkdir(parents=True, exist_ok=True)
        return d

    def mod_files(self):
        d = self.mods_dir()
        return sorted(list(d.glob("*.jar")) + list(d.glob("*.jar.disabled")), key=lambda f: f.name.lower())

    # ── Bedrock Edition (added by add_bedrock.py)
    def page_bedrock(self, p):
        T = self.T
        win = sys.platform == "win32"
        self.header(p, "Bedrock", "launch Minecraft Bedrock Edition")
        found = bedrock_find(self.cfg)
        if found:
            text, fg = "Ready: %s" % found[2], T["accent"]
        elif win:
            text, fg = ("Minecraft Bedrock wasn't found. Install \"Minecraft for Windows\" from the Microsoft Store, "
                        "on the Microsoft account that owns it."), T["dim"]
        elif sys.platform == "darwin":
            text, fg = "Bedrock launching isn't supported on macOS here.", T["dim"]
        else:
            text, fg = ("No Bedrock launcher found. Install mcpelauncher (Flatpak: io.mrarm.mcpelauncher), "
                        "or use \"Choose launcher file\" below."), T["dim"]
        tk.Label(p, text=text, bg=T["bg"], fg=fg, font=(FONT, 10), anchor="w", justify="left",
                 wraplength=640).pack(fill="x", pady=(2, 8))
        tk.Label(p, text="Jinxed only starts Bedrock. You sign in inside Bedrock itself (Microsoft / Xbox account), "
                         "so Jinxed never sees those logins. You need to own the game.",
                 bg=T["bg"], fg=T["dim"], font=(FONT, 9), anchor="w", justify="left", wraplength=640).pack(fill="x", pady=(0, 10))

        def go(preview=False):
            try:
                if preview:
                    bedrock_launch("minecraft-preview:", "uri")
                    self.set_bedrock_status("Starting Minecraft Preview...")
                    return
                f = bedrock_find(self.cfg)
                if not f:
                    self.set_bedrock_status("Bedrock wasn't found, see above.")
                    return
                bedrock_launch(f[0], f[1])
                self.set_bedrock_status("Starting Bedrock...")
                self.core.log("Started Bedrock via %s" % f[2])
            except Exception as e:
                self.set_bedrock_status("Could not start Bedrock: %s" % e)
                self.core.log("Bedrock launch failed: %s" % e)

        def choose():
            path = filedialog.askopenfilename(title="Choose your Bedrock launcher (mcpelauncher or an AppImage)")
            if path:
                self.cfg["bedrock_path"] = path
                save_cfg(self.cfg)
                self.show("Bedrock")

        def guide():
            try:
                if win:
                    os.startfile("ms-windows-store://search/?query=Minecraft%20for%20Windows")
                else:
                    webbrowser.open("https://minecraft-linux.github.io/")
            except Exception as e:
                self.set_bedrock_status("Could not open the page: %s" % e)

        Pill(p, T, "Launch Bedrock", go, filled=True, height=38).pack(fill="x", pady=4)
        if bedrock_preview_available():
            Pill(p, T, "Launch Minecraft Preview", lambda: go(True), height=34).pack(fill="x", pady=4)
        if not win:
            Pill(p, T, "Choose launcher file...", choose, height=34).pack(fill="x", pady=4)
            if self.cfg.get("bedrock_path"):
                def clear():
                    self.cfg["bedrock_path"] = ""
                    save_cfg(self.cfg)
                    self.show("Bedrock")
                Pill(p, T, "Forget chosen file", clear, height=30).pack(fill="x", pady=4)
        Pill(p, T, "Open Microsoft Store" if win else "Open the mcpelauncher install guide", guide, height=34).pack(fill="x", pady=4)
        self.status_lbl = tk.Label(p, text="", bg=T["bg"], fg=T["dim"], font=(FONT, 9), anchor="w", justify="left", wraplength=640)
        self.status_lbl.pack(fill="x", pady=(8, 0))

    def set_bedrock_status(self, msg):
        try:
            self.status_lbl.config(text=msg)
        except Exception:
            pass

    def page_mods(self, p):
        T = self.T
        self.header(p, "Mods", "add your own, toggle or remove")
        box = tk.Listbox(p, bg=T["card"], fg=T["text"], selectbackground=T["accent"], selectforeground="#ffffff",
                         relief="flat", highlightthickness=1, highlightbackground=T["line"], font=(FONT, 10),
                         activestyle="none", selectmode="extended", height=5)
        box.pack(fill="both", expand=True)
        files = self.mod_files()
        for f in files:
            off = f.name.endswith(".disabled")
            box.insert("end", ("[off] " if off else "[on]  ") + (f.name[:-9] if off else f.name))

        def selected():
            return [files[i] for i in box.curselection()]

        def toggle():
            for f in selected():
                f.rename(f.with_name(f.name[:-9]) if f.name.endswith(".disabled") else f.with_name(f.name + ".disabled"))
            self.show("Mods")

        def remove():
            for f in selected():
                f.unlink()
            self.show("Mods")

        bt = tk.Frame(p, bg=T["bg"])
        bt.pack(fill="x", pady=(10, 4))
        for text, cmd in (("Add mod files…", self.add_files), ("Enable / disable", toggle),
                          ("Remove selected", remove), ("Open folder", lambda: self.open_path(self.mods_dir()))):
            Pill(bt, T, text, cmd, height=32, filled=(text.startswith("Add"))).pack(side="left", fill="x", expand=True, padx=3)
        mc, ld = self.cfg["version"], self.cfg["loader"]
        tk.Label(p, text="\nFind mods for %s (%s)" % (mc, LOADERS.get(ld, LOADERS["fabric"])["name"]), bg=T["bg"],
                 fg=T["accent"], font=(FONT, 10, "bold")).pack(anchor="w")
        sr = tk.Frame(p, bg=T["bg"])
        sr.pack(fill="x", pady=(2, 0))
        Pill(sr, T, "Search", lambda: do_search(), width=90, height=30).pack(side="right")
        en = self.entry(sr, self.mod_query, 30)
        en.pack(side="left", fill="x", expand=True, ipady=4, padx=(0, 8))
        res = tk.Listbox(p, bg=T["card"], fg=T["text"], selectbackground=T["accent"], selectforeground="#ffffff",
                         relief="flat", highlightthickness=1, highlightbackground=T["line"], font=(FONT, 9),
                         activestyle="none", selectmode="browse", exportselection=False, height=6)
        res.pack(fill="both", expand=True, pady=(6, 4))
        for h in self.mod_hits:
            res.insert("end", mod_hit_line(h, self.cfg["installed"]))

        def do_search():
            text = en.get().strip()
            if re.search(r"modrinth\.com/", text):   # a pasted link still works
                self.add_modrinth(text)
            else:
                self.search_mods(text, res)

        def install_sel():
            sel = res.curselection()
            if not sel or sel[0] >= len(self.mod_hits):
                self.core.log("Pick a mod from the results first")
                return
            self.add_modrinth(self.mod_hits[sel[0]]["slug"])

        en.bind("<Return>", lambda e: do_search())
        Pill(p, T, "Install selected", install_sel, filled=True, height=34).pack(fill="x")
        tk.Label(p, text="Type a name and press Search, or search with nothing typed to see the most popular.\n"
                         "On Quilt, mods that need Fabric API usually want 'Quilted Fabric API' instead.",
                 bg=T["bg"], fg=T["dim"], font=(FONT, 9), anchor="w", justify="left").pack(fill="x", pady=(4, 0))
        self.status_lbl = tk.Label(p, text="", bg=T["bg"], fg=T["dim"], font=(FONT, 9), anchor="w")
        self.status_lbl.pack(fill="x", pady=(4, 0))

    def search_mods(self, text, box):
        self.search_modrinth("mod", text, box)

    def search_modrinth(self, kind, text, box):
        mc, loader = self.cfg["version"], self.cfg["loader"]
        packs = kind == "resourcepack"
        any_v = packs and self.cfg.get("pack_any_version", False)
        if packs:
            self.pack_query = text
        else:
            self.mod_query = text
        if not packs and loader not in LOADERS:
            self.core.log("Mods need the Fabric or Quilt loader (Play page). Showing Fabric mods.")
        else:
            self.core.log("Searching Modrinth…")

        def work():
            try:
                hits, err = modrinth_search(text, mc, loader, kind=kind, any_version=any_v), None
            except Exception as e:
                hits, err = [], e

            def show_hits():
                if self.page != ("Packs" if packs else "Mods"):
                    return
                have = installed_pack_slugs(self.cfg) if packs else set(self.cfg["installed"])
                try:
                    box.delete(0, "end")
                    if not err:
                        for h in hits:
                            box.insert("end", mod_hit_line(h, have))
                except tk.TclError:
                    return
                if packs:
                    self.pack_hits = [] if err else hits
                else:
                    self.mod_hits = [] if err else hits
                if err:
                    self.core.log("Search failed: %s" % err)
                    return
                noun = "packs" if packs else "mods"
                self.core.log("Found %d %s. Pick one and press Install selected." % (len(hits), noun) if hits else
                              "No %s found%s for %s" % (noun, " for '%s'" % text if text else "",
                                                       "any version" if any_v else mc))

            self.q.put(("call", show_hits))

        threading.Thread(target=work, daemon=True).start()

    # ── resource packs
    def packs_dir(self):
        d = GAME / "resourcepacks"
        d.mkdir(parents=True, exist_ok=True)
        return d

    def pack_files(self):
        return sorted((f for f in self.packs_dir().iterdir() if f.is_dir() or f.suffix.lower() == ".zip"),
                      key=lambda f: f.name.lower())

    def page_packs(self, p):
        T = self.T
        self.header(p, "Resource packs", "textures, add your own or find some")
        box = tk.Listbox(p, bg=T["card"], fg=T["text"], selectbackground=T["accent"], selectforeground="#ffffff",
                         relief="flat", highlightthickness=1, highlightbackground=T["line"], font=(FONT, 10),
                         activestyle="none", selectmode="extended", height=5)
        box.pack(fill="both", expand=True)
        files = self.pack_files()
        for f in files:
            box.insert("end", f.name + ("   [folder]" if f.is_dir() else "   (%.1f MB)" % (f.stat().st_size / 1048576)))

        def remove():
            chosen = [files[i] for i in box.curselection()]
            if not chosen:
                return
            if any(f.is_dir() for f in chosen) and not messagebox.askyesno(
                    "Remove packs", "Delete the selected pack folder(s) and everything inside them?"):
                return
            for f in chosen:
                shutil.rmtree(f) if f.is_dir() else f.unlink()
            self.show("Packs")

        bt = tk.Frame(p, bg=T["bg"])
        bt.pack(fill="x", pady=(10, 4))
        for text, cmd in (("Add pack files…", self.add_pack_files), ("Remove selected", remove),
                          ("Open folder", lambda: self.open_path(self.packs_dir()))):
            Pill(bt, T, text, cmd, height=32, filled=text.startswith("Add")).pack(side="left", fill="x", expand=True, padx=3)

        any_v = self.cfg.get("pack_any_version", False)
        tk.Label(p, text="\nFind resource packs for %s" % ("any version" if any_v else self.cfg["version"]),
                 bg=T["bg"], fg=T["accent"], font=(FONT, 10, "bold")).pack(anchor="w")
        sr = tk.Frame(p, bg=T["bg"])
        sr.pack(fill="x", pady=(2, 0))
        Pill(sr, T, "Search", lambda: self.search_modrinth("resourcepack", en.get().strip(), res), width=90,
             height=30).pack(side="right")
        en = self.entry(sr, self.pack_query, 30)
        en.pack(side="left", fill="x", expand=True, ipady=4, padx=(0, 8))
        res = tk.Listbox(p, bg=T["card"], fg=T["text"], selectbackground=T["accent"], selectforeground="#ffffff",
                         relief="flat", highlightthickness=1, highlightbackground=T["line"], font=(FONT, 9),
                         activestyle="none", selectmode="browse", exportselection=False, height=5)
        res.pack(fill="both", expand=True, pady=(6, 4))
        have = installed_pack_slugs(self.cfg)
        for h in self.pack_hits:
            res.insert("end", mod_hit_line(h, have))

        def install_sel():
            sel = res.curselection()
            if not sel or sel[0] >= len(self.pack_hits):
                self.core.log("Pick a pack from the results first")
                return
            self.install_pack(self.pack_hits[sel[0]]["slug"])

        en.bind("<Return>", lambda e: self.search_modrinth("resourcepack", en.get().strip(), res))
        Pill(p, T, "Install selected", install_sel, filled=True, height=34).pack(fill="x")
        r = self.row(p, "Show packs for any version")
        Switch(r, T, any_v, lambda v: (self.set_cfg("pack_any_version", v), setattr(self, "pack_hits", []),
                                       self.show("Packs"))).pack(side="right")
        tk.Label(p, text="Installed packs show up in the game under Options > Resource Packs. Newer Minecraft versions\n"
                         "have fewer packs tagged for them; 'any version' lists more, but they may not fully work.",
                 bg=T["bg"], fg=T["dim"], font=(FONT, 9), anchor="w", justify="left").pack(fill="x")
        self.status_lbl = tk.Label(p, text="", bg=T["bg"], fg=T["dim"], font=(FONT, 9), anchor="w")
        self.status_lbl.pack(fill="x", pady=(4, 0))

    def add_pack_files(self):
        paths = filedialog.askopenfilenames(title="Choose resource packs", filetypes=[("Resource packs", "*.zip"), ("All files", "*")])
        names = []
        for raw in paths or ():
            src_ = Path(raw)
            if src_.suffix.lower() == ".zip":
                shutil.copy2(src_, self.packs_dir() / src_.name)
                names.append(src_.name)
        self.show("Packs")
        if paths:
            self.core.log("Added %d pack(s): %s" % (len(names), ", ".join(names)) if names else "Only .zip resource packs can be added")

    def install_pack(self, slug):
        mc, any_v = self.cfg["version"], self.cfg.get("pack_any_version", False)

        def work():
            try:
                self.core.log("Adding %s…" % slug)
                fn = self.core.pack_install(slug, mc, any_v)
                if fn:
                    self.cfg.setdefault("installed_packs", {})[slug] = fn
                    save_cfg(self.cfg)
                    self.core.log("Added %s. Turn it on in the game under Options > Resource Packs." % fn)
            except Exception as e:
                self.core.log("Failed: %s" % e)
            self.q.put(("call", lambda: self.show("Packs") if self.page == "Packs" else None))

        threading.Thread(target=work, daemon=True).start()

    def add_files(self):
        paths = filedialog.askopenfilenames(title="Choose mod jars", filetypes=[("Mod jars", "*.jar"), ("All files", "*")])
        names = []
        for raw in paths or ():
            src = Path(raw)
            if src.suffix.lower() != ".jar":
                continue
            shutil.copy2(src, self.mods_dir() / src.name)
            names.append(src.name)
        self.show("Mods")
        if paths:
            self.core.log("Added %d mod(s): %s" % (len(names), ", ".join(names)) if names else "Only .jar files can be added")

    def add_modrinth(self, text):
        m = re.search(r"modrinth\.com/(?:mod|plugin|datapack|resourcepack|shader)/([\w.-]+)", text)
        slug = m.group(1) if m else text.strip().rstrip("/").split("/")[-1]
        if not re.fullmatch(r"[\w.-]{2,64}", slug):
            self.core.log("Enter a Modrinth link or project name")
            return
        mc = self.cfg["version"]

        def work():
            before = {f.name for f in self.mod_files()}
            try:
                self.core.log("Adding %s for %s…" % (slug, mc))
                self.core.modrinth_install(slug, mc, self.cfg, set())
                save_cfg(self.cfg)
            except Exception as e:
                self.core.log("Failed: %s" % e)
            new = sorted({f.name for f in self.mod_files()} - before)
            self.q.put(("call", lambda: self.show("Mods") if self.page == "Mods" else None))
            self.core.log("Added: " + ", ".join(new) if new else "Nothing added (no Fabric build of %s for %s?)" % (slug, mc))

        threading.Thread(target=work, daemon=True).start()

    def install_fabric_api(self):
        mc = self.cfg["version"]

        def work():
            try:
                self.core.log("Looking up Fabric API for %s…" % mc)
                q = urllib.parse.urlencode({"game_versions": json.dumps([mc]), "loaders": json.dumps(["fabric"])})
                vs = get_json("https://api.modrinth.com/v2/project/fabric-api/version?" + q)
                if not vs:
                    raise RuntimeError("No Fabric API build for " + mc + " yet")
                f = next((x for x in vs[0]["files"] if x.get("primary")), vs[0]["files"][0])
                download(f["url"], self.mods_dir() / f["filename"], f["hashes"].get("sha1"))
                self.core.log("Installed " + f["filename"])
                self.q.put(("call", lambda: self.show("Mods") if self.page == "Mods" else None))
            except Exception as e:
                self.core.log("Fabric API install failed: %s" % e)

        threading.Thread(target=work, daemon=True).start()

    def page_account(self, p):
        T = self.T
        a = self.cfg["account"]
        self.header(p, "Account", "who you play as")
        kind = "Microsoft" if a.get("type") == "ms" else "Offline"
        self.acct_lbl = tk.Label(p, text="Signed in as %s  (%s)" % (a.get("name", "Player"), kind), bg=T["bg"],
                                 fg=T["text"], font=(FONT, 11), anchor="w", justify="left", wraplength=560)
        self.acct_lbl.pack(fill="x", pady=(0, 14))
        if a.get("type") == "ms":
            Pill(p, T, "Sign out", self.sign_out, height=30).pack(fill="x", pady=(0, 14))
        if a.get("type") == "ms":
            Pill(p, T, "Sign out (removes the saved login from this computer)", self.sign_out,
                 height=32).pack(fill="x", pady=(0, 12))

        tk.Label(p, text="Offline account (singleplayer and offline-mode servers only)", bg=T["bg"], fg=T["dim"], font=(FONT, 9)).pack(anchor="w")
        r = self.row(p, "Username")
        Pill(r, T, "Use", lambda: self.use_offline(en.get()), width=80, height=30).pack(side="right")
        en = self.entry(r, a.get("name", "Player") if a.get("type") != "ms" else "Player", 20)
        en.pack(side="right", padx=8, ipady=4)

        tk.Label(p, text="\nMicrosoft account (needed for online servers)", bg=T["bg"], fg=T["dim"], font=(FONT, 9)).pack(anchor="w")
        saved = self.cfg.get("ms_client_id", "")
        if saved and not getattr(self, "show_id", False):
            r = self.row(p, "Microsoft app ID")
            tk.Label(r, text="saved (hidden)", bg=T["bg"], fg=T["dim"], font=(FONT, 10)).pack(side="right")
            Pill(p, T, "Sign in with Microsoft", lambda: self.ms_login(saved), filled=True, height=36).pack(fill="x", pady=(10, 4))
            Pill(p, T, "Change app ID", lambda: (setattr(self, "show_id", True), self.show("Account")), height=30).pack(fill="x", pady=4)
            return
        r = self.row(p, "Azure client ID")
        cid = self.entry(r, saved, 38)
        cid.pack(side="right", ipady=4)
        cid.bind("<FocusOut>", lambda e: self.set_cfg("ms_client_id", cid.get().strip()))
        Pill(p, T, "Sign in with Microsoft", lambda: self.ms_login(cid.get().strip()), height=36).pack(fill="x", pady=(10, 4))

    def sign_out(self):
        self.set_cfg("account", {"type": "offline", "name": "Player"})
        self.core.log("Signed out of Microsoft")
        self.show("Account")

    def use_offline(self, name):
        name = name.strip()
        if not re.fullmatch(r"\w{3,16}", name):
            self.acct_lbl.configure(text="Username must be 3-16 letters, numbers or underscores")
            return
        self.set_cfg("account", {"type": "offline", "name": name})
        self.show("Account")

    def ms_login(self, cid):
        if not cid:
            self.acct_lbl.configure(text="Paste your Azure client ID first")
            return
        self.set_cfg("ms_client_id", cid)
        self.show_id = False

        def say(t):
            self.q.put(("call", lambda: self.acct_lbl.configure(text=t) if self.acct_lbl else None))

        def work():
            try:
                ms = MSAuth(cid)
                dc = ms.device_start()
                say("Open %s and enter the code:  %s" % (dc["verification_uri"], dc["user_code"]))
                webbrowser.open(dc["verification_uri"])
                acct = ms.finish(ms.device_poll(dc))
                self.set_cfg("account", acct)
                self.core.log("Signed in as " + acct["name"])
                self.q.put(("call", lambda: self.show("Account")))
            except Exception as e:
                say("Login failed: %s" % e)

        threading.Thread(target=work, daemon=True).start()

    # ── skin editor
    def page_skin(self, p):
        T, Z = self.T, 6
        self.header(p, "Skin", "skins and capes")
        tab = self.cfg.get("skin_tab", "Skin")
        tabs = tk.Frame(p, bg=T["bg"])
        tabs.pack(fill="x", pady=(0, 8))
        for n in ("Skin", "Cape"):
            Pill(tabs, T, n, lambda n=n: (self.set_cfg("skin_tab", n), self.show("Skin")), height=30, width=120,
                 active=n == tab).pack(side="left", padx=(0, 6))
        if tab == "Cape":
            self.cape_editor(p)
            return
        saved = ROOT / "skin.png"
        if getattr(self, "skin_px", None) is None:
            try:
                self.skin_px = png_read(saved.read_bytes())
            except Exception:
                self.skin_px = blank_skin()
            self.skin_col, self.skin_tool, self.skin_undo = (200, 40, 60), "Pencil", []
        slim = self.cfg.get("skin_slim", False)

        body = tk.Frame(p, bg=T["bg"])
        body.pack(fill="both", expand=True)
        canvas = tk.Canvas(body, width=64 * Z, height=64 * Z, bg=T["card"], highlightthickness=0, cursor="crosshair")
        canvas.pack(side="left", anchor="n")
        side = tk.Frame(body, bg=T["bg"])
        side.pack(side="left", fill="both", expand=True, padx=(12, 0))
        preview = tk.Canvas(side, width=16 * 5, height=32 * 5, bg=T["card"], highlightthickness=0)

        def hexc(c):
            return "#%02x%02x%02x" % c[:3]

        def colour_at(x, y):
            c = self.skin_px[y][x]
            if c[3]:
                return hexc(c)
            return T["card"] if (x // 4 + y // 4) % 2 else T["panel"]   # checkerboard = see-through

        cells = [[canvas.create_rectangle(x * Z, y * Z, x * Z + Z, y * Z + Z, width=0, fill=colour_at(x, y))
                  for x in range(64)] for y in range(64)]
        for _, ix, iy, ox, oy, w, h, _, _ in skin_parts(slim):   # outline where each front face is
            canvas.create_rectangle(ix * Z, iy * Z, (ix + w) * Z, (iy + h) * Z, outline="#ffffff")
            canvas.create_rectangle(ox * Z, oy * Z, (ox + w) * Z, (oy + h) * Z, outline=T["accent"])

        def draw_preview():
            preview.delete("all")
            for _, ix, iy, ox, oy, w, h, vx, vy in skin_parts(slim):
                for j in range(h):
                    for i in range(w):
                        c = self.skin_px[oy + j][ox + i]
                        if not c[3]:
                            c = self.skin_px[iy + j][ix + i]
                        if c[3]:
                            x, y = (vx + i) * 5, (vy + j) * 5
                            preview.create_rectangle(x, y, x + 5, y + 5, width=0, fill=hexc(c))

        def repaint(points):
            for x, y in points:
                canvas.itemconfig(cells[y][x], fill=colour_at(x, y))

        def keep():
            try:
                saved.parent.mkdir(parents=True, exist_ok=True)
                saved.write_bytes(png_write(self.skin_px))
            except OSError as e:
                say("Could not save: %s" % e)

        def remember():
            self.skin_undo.append([row[:] for row in self.skin_px])
            del self.skin_undo[:-30]

        def paint(e, first):
            x, y = int(canvas.canvasx(e.x)) // Z, int(canvas.canvasy(e.y)) // Z
            if not (0 <= x < 64 and 0 <= y < 64):
                return
            tool = self.skin_tool
            if tool == "Picker":
                if first and self.skin_px[y][x][3]:
                    set_colour(self.skin_px[y][x][:3])
                return
            if first:
                remember()
            col = (0, 0, 0, 0) if tool == "Eraser" else self.skin_col + (255,)
            if tool == "Fill":
                if first:
                    repaint(flood_fill(self.skin_px, x, y, col))
            elif self.skin_px[y][x] != col:
                self.skin_px[y][x] = col
                repaint([(x, y)])

        def release(e):
            keep()
            draw_preview()

        canvas.bind("<Button-1>", lambda e: paint(e, True))
        canvas.bind("<B1-Motion>", lambda e: paint(e, False))
        canvas.bind("<ButtonRelease-1>", release)

        preview.pack(pady=(0, 6))
        tools = {}

        def set_tool(n):
            self.skin_tool = n
            for k, pill in tools.items():
                pill.active = k == n
                pill.draw()

        grid = tk.Frame(side, bg=T["bg"])
        grid.pack(fill="x")
        for i, n in enumerate(("Pencil", "Eraser", "Fill", "Picker")):
            tools[n] = Pill(grid, T, n, lambda n=n: set_tool(n), height=28, active=n == self.skin_tool)
            tools[n].grid(row=i // 2, column=i % 2, sticky="ew", padx=2, pady=2)
        grid.columnconfigure(0, weight=1)
        grid.columnconfigure(1, weight=1)

        swatch = tk.Label(side, text="Colour (click)", bg=hexc(self.skin_col), fg="#ffffff", font=(FONT, 10),
                          cursor="hand2", pady=4)
        swatch.pack(fill="x", padx=2, pady=4)

        def set_colour(c):
            self.skin_col = tuple(int(v) for v in c[:3])
            swatch.configure(bg=hexc(self.skin_col), fg="#000000" if sum(self.skin_col) > 380 else "#ffffff")

        def choose(e):
            rgb = colorchooser.askcolor(color=hexc(self.skin_col), title="Pick a colour")[0]
            if rgb:
                set_colour(rgb)
                if self.skin_tool in ("Eraser", "Picker"):
                    set_tool("Pencil")

        swatch.bind("<Button-1>", choose)
        set_colour(self.skin_col)

        status = tk.Label(p, text="White boxes: front of the body. Coloured boxes: the outer layer (hat, jacket).",
                          bg=T["bg"], fg=T["dim"], font=(FONT, 9), anchor="w", justify="left", wraplength=560)

        def say(t):
            try:
                status.configure(text=t)
            except tk.TclError:
                pass

        def redraw():
            keep()
            repaint((x, y) for y in range(64) for x in range(64))
            draw_preview()

        def undo():
            if self.skin_undo:
                self.skin_px = self.skin_undo.pop()
                redraw()

        def load():
            path = filedialog.askopenfilename(title="Open a skin", filetypes=[("PNG skin", "*.png"), ("All files", "*")])
            if not path:
                return
            try:
                px = png_read(Path(path).read_bytes())
            except Exception as e:
                say("Could not open it: %s" % e)
                return
            remember()
            self.skin_px = px
            redraw()

        def export():
            path = filedialog.asksaveasfilename(title="Save skin", defaultextension=".png", initialfile="skin.png")
            if not path:
                return
            try:
                Path(path).write_bytes(png_write(self.skin_px))
                say("Saved %s" % path)
            except OSError as e:
                say("Could not save: %s" % e)

        def online(job, done):
            if self.cfg["account"].get("type") != "ms":
                say("Sign in with Microsoft on the Account page first.")
                return
            say("Talking to Minecraft…")

            def work():
                try:
                    result = job(auth_for_launch(self.cfg, self.core.log)[2])
                    self.q.put(("call", lambda: done(result)))
                except Exception as e:
                    msg = "Failed: %s" % e
                    self.q.put(("call", lambda: say(msg)))

            threading.Thread(target=work, daemon=True).start()

        def upload():
            png = png_write(self.skin_px)
            online(lambda token: upload_skin(token, png, slim),
                   lambda _: say("Skin uploaded. Restart Minecraft if it is running."))

        def fetch():
            def done(result):
                try:
                    px = png_read(result[0])
                except Exception as e:
                    say("Could not open it: %s" % e)
                    return
                remember()
                self.skin_px = px
                keep()
                self.set_cfg("skin_slim", result[1])
                if self.page == "Skin":
                    self.show("Skin")

            online(current_skin, done)

        for text, cmd in (("Arms: %s" % ("slim" if slim else "classic"),
                           lambda: (self.set_cfg("skin_slim", not slim), self.show("Skin"))),
                          ("Undo", undo), ("Upload Skin", load), ("Save PNG", export),
                          ("Get my skin", fetch), ("Save Skin", upload)):
            Pill(side, T, text, cmd, height=28, filled=text == "Save Skin").pack(fill="x", padx=2, pady=2)
        status.pack(fill="x", pady=(6, 0))
        draw_preview()

    # ── capes (only the ones the account owns)
    def cape_editor(self, p):
        T, Z = self.T, 5
        status = tk.Label(p, text="", bg=T["bg"], fg=T["dim"], font=(FONT, 10), anchor="w", justify="left",
                          wraplength=560)

        def say(t):
            try:
                status.configure(text=t)
            except tk.TclError:
                pass

        if self.cfg["account"].get("type") != "ms":
            say("Sign in with Microsoft on the Account page to see your capes.")
            status.pack(fill="x")
            return

        def run(job):
            self.cape_busy = True

            def done(result, error):
                self.cape_busy = False
                if error:
                    self.cape_error = error
                else:
                    self.cape_list, self.cape_error = result, ""
                if self.page == "Skin" and self.cfg.get("skin_tab") == "Cape":
                    self.show("Skin")

            def work():
                try:
                    token = auth_for_launch(self.cfg, self.core.log)[2]
                    found = []
                    for c in job(token):
                        try:
                            px = png_read(http_get(c["url"].replace("http://", "https://", 1)), cape=True)
                        except Exception:
                            px = None   # no picture, the cape can still be picked
                        found.append(dict(c, px=px))
                    self.q.put(("call", lambda: done(found, "")))
                except Exception as e:
                    msg = "Failed: %s" % e
                    self.q.put(("call", lambda: done(None, msg)))

            threading.Thread(target=work, daemon=True).start()

        def refresh():
            if not getattr(self, "cape_busy", False):
                self.cape_error = ""
                say("Loading your capes…")
                run(account_capes)

        def wear(cape_id):
            if not getattr(self, "cape_busy", False):
                say("Changing your cape…")
                run(lambda token: set_cape(token, cape_id))

        owner = self.cfg["account"].get("uuid")
        if getattr(self, "cape_owner", None) != owner:   # signed in as someone else: forget the old list
            self.cape_owner, self.cape_list, self.cape_error = owner, None, ""
        capes = getattr(self, "cape_list", None)
        if capes:
            grid = tk.Frame(p, bg=T["bg"])
            grid.pack(anchor="w")
            worn = any(c.get("state") == "ACTIVE" for c in capes)
            cards = [(c.get("alias") or "Cape", c["id"], c.get("px"), c.get("state") == "ACTIVE") for c in capes]
            cards.append(("No cape", None, None, not worn))
            for i, (label, cape_id, px, on) in enumerate(cards):
                card = tk.Frame(grid, bg=T["bg"])
                card.grid(row=i // 4, column=i % 4, padx=(0, 10), pady=(0, 8), sticky="n")
                pic = tk.Canvas(card, width=10 * Z, height=16 * Z, bg=T["card"], highlightthickness=0)
                pic.pack(pady=(0, 3))
                if px:
                    for y in range(16):
                        for x in range(10):
                            c = px[1 + y][1 + x]
                            if c[3]:
                                pic.create_rectangle(x * Z, y * Z, x * Z + Z, y * Z + Z, width=0,
                                                     fill="#%02x%02x%02x" % c[:3])
                Pill(card, T, label, lambda c=cape_id: wear(c), height=28, width=130, active=on).pack()
        elif capes is not None:
            say("This account doesn't own any capes.")

        Pill(p, T, "Refresh capes", refresh, height=30).pack(fill="x", pady=(4, 6))
        status.pack(fill="x")
        if getattr(self, "cape_error", ""):
            say(self.cape_error)
        elif getattr(self, "cape_busy", False):
            say("Loading your capes…")
        elif capes is None:
            refresh()

    def page_appearance(self, p):
        T = self.T
        self.header(p, "Appearance", "dark mode, pick your accent")
        tk.Label(p, text="Click or drag along the bar to choose an accent colour.", bg=T["bg"], fg=T["dim"],
                 font=(FONT, 9)).pack(anchor="w", pady=(0, 8))
        lbl = tk.Label(p, text="Hue %d°" % self.cfg["hue"], bg=T["bg"], fg=T["accent"], font=(FONT, 11))
        prev = Pill(p, T, "Preview", lambda: None, filled=True, height=40)

        def drag(h):
            prev.T = palette(h)
            prev.draw()
            lbl.configure(text="Hue %d°" % h, fg=palette(h)["accent"])

        def commit(h):
            self.set_cfg("hue", h)
            self.show("Appearance")

        HueBar(p, T, self.cfg["hue"], drag, commit).pack(fill="x")
        lbl.pack(anchor="w", pady=(8, 8))
        prev.pack(fill="x", pady=4)

    def set_profile(self, n):
        self.set_cfg("profile", n)
        self.set_cfg("ram", recommended_ram(n))
        self.show("Optimize")

    def page_optimize(self, p):
        T = self.T
        prof = self.cfg["profile"]
        self.header(p, "Optimize", "FPS, entities and load time")
        r = self.row(p, "Profile")
        for n in reversed(PROFILES):
            Pill(r, T, n, lambda n=n: self.set_profile(n), active=prof == n, width=104, height=30).pack(side="right", padx=(6, 0))
        tk.Label(p, text="%s. Memory: %d MB (system has %d MB; change it in Settings)." % (PROFILE_INFO[prof], self.cfg["ram"], sys_ram_mb()),
                 bg=T["bg"], fg=T["dim"], font=(FONT, 9), anchor="w", justify="left", wraplength=640).pack(fill="x", pady=(0, 6))
        Pill(p, T, "Apply %s video settings to options.txt" % prof, self.apply_video_clicked, height=32).pack(fill="x", pady=2)
        tk.Label(p, text="Close the game first. A backup is kept as options.txt.bak.", bg=T["bg"], fg=T["dim"],
                 font=(FONT, 9)).pack(anchor="w")
        tk.Label(p, text="\nPerformance mods (Fabric / Quilt)", bg=T["bg"], fg=T["accent"], font=(FONT, 10, "bold")).pack(anchor="w")
        mods = self.mods_dir()
        for slug, name, desc in OPT_MODS:
            fn = self.cfg["installed"].get(slug)
            done = bool(fn) and (mods / fn).exists()
            r = tk.Frame(p, bg=T["bg"])
            r.pack(fill="x", pady=1)
            tk.Label(r, text=("✓ " if done else "  ") + name, bg=T["bg"], fg=T["accent"] if done else T["text"],
                     font=(FONT, 10), width=19, anchor="w").pack(side="left")
            tk.Label(r, text=desc, bg=T["bg"], fg=T["dim"], font=(FONT, 9)).pack(side="left")
            Switch(r, T, slug in self.cfg["opt_sel"], lambda v, s=slug: self.toggle_opt(s, v)).pack(side="right")
        Pill(p, T, "Install / update selected", self.install_opt_mods, filled=True, height=38).pack(fill="x", pady=(10, 4))
        self.status_lbl = tk.Label(p, text="", bg=T["bg"], fg=T["dim"], font=(FONT, 9), anchor="w")
        self.status_lbl.pack(fill="x")

    def toggle_opt(self, slug, on):
        sel = [s for s in self.cfg["opt_sel"] if s != slug] + ([slug] if on else [])
        self.set_cfg("opt_sel", sel)

    def apply_video_clicked(self):
        try:
            apply_video(self.cfg["profile"])
            self.core.log("Applied %s video settings. Backup: options.txt.bak" % self.cfg["profile"])
        except Exception as e:
            self.core.log("Could not write options.txt: %s" % e)

    def install_opt_mods(self):
        mc = self.cfg["version"]
        sel = [m[0] for m in OPT_MODS if m[0] in self.cfg["opt_sel"]]
        if not sel:
            return

        def work():
            try:
                self.core.log("Installing %d mods for %s…" % (len(sel), mc))
                seen = set()
                for s_ in sel:
                    self.core.modrinth_install(s_, mc, self.cfg, seen)
                save_cfg(self.cfg)
                self.core.log("Done. Use the Fabric or Quilt loader on the Play page.")
            except Exception as e:
                self.core.log("Mod install failed: %s" % e)
            self.q.put(("call", lambda: self.show("Optimize") if self.page == "Optimize" else None))

        threading.Thread(target=work, daemon=True).start()

    def page_settings(self, p):
        T = self.T
        self.header(p, "Settings", "memory, java, folders")
        r = self.row(p, "Memory (MB)")
        lbl = tk.Label(r, text=str(self.cfg["ram"]), bg=T["bg"], fg=T["accent"], font=(FONT, 10), width=6)
        lbl.pack(side="right")

        def on_ram(v):
            lbl.configure(text=v)
            self.set_cfg("ram", int(float(v)))

        sc = tk.Scale(r, from_=1024, to=16384, resolution=512, orient="horizontal", showvalue=False, length=300,
                      command=on_ram, bg=T["bg"], fg=T["text"], troughcolor=T["card"], activebackground=T["accent"],
                      highlightthickness=0, relief="flat", bd=0)
        sc.set(self.cfg["ram"])
        sc.pack(side="right")

        for label, key, w in (("Java path (blank = auto)", "java", 38), ("Extra JVM args", "jvm_args", 38)):
            r = self.row(p, label)
            e = self.entry(r, self.cfg[key], w)
            e.pack(side="right", ipady=4)
            e.bind("<FocusOut>", lambda ev, k=key, e=e: self.set_cfg(k, e.get().strip()))
            e.bind("<Return>", lambda ev, k=key, e=e: self.set_cfg(k, e.get().strip()))

        r = self.row(p, "Use GameMode (if installed)")
        Switch(r, T, self.cfg["gamemode"], lambda v: self.set_cfg("gamemode", v)).pack(side="right")
        r = self.row(p, "Use dedicated GPU (hybrid laptops)")
        Switch(r, T, self.cfg["gpu"], lambda v: self.set_cfg("gpu", v)).pack(side="right")

        tk.Label(p, text="\nGame folder: %s\nShared files: %s" % (GAME, MC), bg=T["bg"], fg=T["dim"],
                 font=(FONT, 9), justify="left").pack(anchor="w")
        Pill(p, T, "Open game folder", lambda: self.open_path(GAME), height=34).pack(fill="x", pady=(12, 4))
        Pill(p, T, "Add to app menu + desktop (with icon)", self.add_shortcut, height=34).pack(fill="x", pady=4)
        self.status_lbl = tk.Label(p, text="", bg=T["bg"], fg=T["dim"], font=(FONT, 9), anchor="w")
        self.status_lbl.pack(fill="x")

    def add_shortcut(self):
        try:
            path = install_shortcut()
            self.core.log("Menu entry created: %s" % path)
            msg = "Added to the app menu and your Desktop. Double-click the Desktop icon (right-click -> Allow Launching if asked).\nFile: %s" % path
        except Exception as e:
            self.core.log("Could not create menu entry: %s" % e)
            msg = "Could not create the menu entry: %s" % e
        try:   # show the result on this page, not only in the collapsed log
            self.status_lbl.config(text=msg, justify="left", wraplength=640)
        except Exception:
            pass

    def open_path(self, path):
        Path(path).mkdir(parents=True, exist_ok=True)
        subprocess.Popen(["xdg-open", str(path)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    # ── custom HTML
    def run_html(self, i):
        """Open the HTML of button i in the web browser."""
        html = load_html_buttons()[i]["html"]
        if not html.strip():
            if HTML_EDITABLE:
                self.html_window(i)
            else:
                messagebox.showinfo("Jinxed Launcher", "Nothing has been added to this option yet.")
            return
        try:
            page = ROOT / "html" / ("option%d.html" % (i + 1))
            page.parent.mkdir(parents=True, exist_ok=True)
            page.write_text(html, encoding="utf-8")
            self.open_in_browser(page)
        except Exception as e:
            messagebox.showerror("Jinxed Launcher", "Could not open it: %s" % e)

    def html_window(self, i):
        """Owner only: set the name of button i and choose its HTML file."""
        if not HTML_EDITABLE:
            return
        T = self.T
        current = load_html_buttons()[i]
        chosen = {"html": current["html"], "file": current["file"]}
        win = tk.Toplevel(self.root)
        win.title("Edit option %d" % (i + 1))
        win.geometry("520x220")
        win.configure(bg=T["bg"])
        top = tk.Frame(win, bg=T["bg"])
        top.pack(fill="x", padx=12, pady=(14, 8))
        tk.Label(top, text="Button name", bg=T["bg"], fg=T["text"], font=(FONT, 10)).pack(side="left")
        name = self.entry(top, current["name"])
        name.pack(side="right", ipady=4)
        have = current["file"] or ("saved HTML" if current["html"] else "none yet")
        status = tk.Label(win, text="HTML file: %s" % have, bg=T["bg"], fg=T["dim"], font=(FONT, 10), anchor="w")
        status.pack(fill="x", padx=12, pady=(0, 8))

        def choose():
            path = filedialog.askopenfilename(parent=win, title="Choose an HTML file",
                                              filetypes=[("HTML files", "*.html *.htm"), ("All files", "*")])
            if not path:
                return
            try:
                text = Path(path).read_text(encoding="utf-8", errors="replace")
            except OSError as e:
                status.config(text="Could not read that file: %s" % e)
                return
            chosen["html"], chosen["file"] = text, Path(path).name
            status.config(text="HTML file: %s  (press Save)" % chosen["file"])

        def save():
            buttons = load_html_buttons()
            buttons[i] = {"name": name.get().strip()[:30] or "Option %d" % (i + 1),
                          "html": chosen["html"], "file": chosen["file"]}
            try:
                HTML_FILE.write_text(json.dumps(buttons, indent=2), encoding="utf-8")
            except OSError as e:
                status.config(text="Could not save: %s" % e)
                return
            win.destroy()
            if self.page == "Play":
                self.show("Play")

        Pill(win, T, "Choose HTML file", choose, height=36).pack(fill="x", padx=9, pady=4)
        Pill(win, T, "Save", save, filled=True, height=36).pack(fill="x", padx=9, pady=4)

    def open_in_browser(self, path):
        if sys.platform.startswith("linux"):
            env = dict(os.environ)
            if getattr(sys, "frozen", False):   # release build: don't hand its bundled libraries to the browser
                orig = env.pop("LD_LIBRARY_PATH_ORIG", None)
                env.pop("LD_LIBRARY_PATH", None)
                if orig is not None:
                    env["LD_LIBRARY_PATH"] = orig
            subprocess.Popen(["xdg-open", str(path)], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        elif not webbrowser.open(path.as_uri()):
            raise RuntimeError("no web browser found")

    # ── play flow
    def play(self):
        if self.busy:
            return
        if self.leave_missing_instance():
            self.show("Play")
            return
        self.busy = True
        self.show("Play")
        mc, loader = self.cfg["version"], self.cfg["loader"]
        threading.Thread(target=self.play_worker, args=(mc, loader), daemon=True).start()

    def play_worker(self, mc, loader):
        log = self.core.log
        try:
            log("── %s (%s) ──" % (mc, loader))
            vid = self.core.install(mc, loader)
            auth = auth_for_launch(self.cfg, log)
            cmd = self.core.build_cmd(vid, self.cfg, auth)
            self.core.progress(1.0, "running")
            log("Starting game as %s…" % auth[0])
            game, started = GAME, time.time()
            proc = subprocess.Popen(cmd, cwd=str(game), env=launch_env(self.cfg), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
            for line in proc.stdout:
                log(line.rstrip())
            code = proc.wait()
            log("Game exited with code %s" % code)
            if code > 0:  # a negative code means the game was killed, not crashed
                for ln in crash_summary(code, game, started):
                    log(ln)
                self.core.progress(0.0, "game exited with an error (code %s), see log" % code)
            else:
                self.core.progress(0.0, "")
        except Exception as e:
            log("ERROR: %s" % e)
            self.core.progress(0.0, "failed, see log")
        finally:
            def done():
                self.busy = False
                if self.page == "Play":
                    self.show("Play")
            self.q.put(("call", done))


def main():
    if "--install" in sys.argv:
        print("Menu entry created:", install_shortcut())
        return
    App().root.mainloop()


if __name__ == "__main__":
    main()
