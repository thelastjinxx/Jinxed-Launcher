#!/usr/bin/env python3
"""Jinxed Updater - replaces your existing Jinxed Launcher with the newest GitHub release.

Standard library only. Works on Windows and Linux.

    python jinxed_updater.py                 find your launcher and update it
    python jinxed_updater.py /path/to/file   update that exact launcher file
    python jinxed_updater.py --force         reinstall even if already on the newest release
    python jinxed_updater.py --pre           also consider pre-releases (beta builds)

It updates whatever you already have:
  * a compiled launcher (Jinxed-Launcher-Windows.exe / Jinxed-Launcher-Linux), or
  * a Python launcher (jinxed_launcher*.py) - the release's .py file is written over it,
    keeping YOUR file name.
Close the launcher first. The old file is kept as <name>.bak.
"""
import hashlib
import json
import os
import shutil
import sys
import urllib.error
import urllib.request
from pathlib import Path

REPO = "thelastjinxx/Jinxed-Launcher"
API_LATEST = os.environ.get("JINXED_UPDATE_API", "https://api.github.com/repos/%s/releases/latest" % REPO)
API_LIST = os.environ.get("JINXED_UPDATE_API", "https://api.github.com/repos/%s/releases?per_page=10" % REPO)
IS_WIN = sys.platform == "win32"
ASSET = "Jinxed-Launcher-Windows.exe" if IS_WIN else "Jinxed-Launcher-Linux"
STATE = Path.home() / ".jinxed-launcher" / "installed_builds.json"   # {launcher path: release tag}
MAGIC = b"MZ" if IS_WIN else b"\x7fELF"
FROZEN = getattr(sys, "frozen", False)
SELF = Path(sys.executable if FROZEN else __file__).resolve()
HERE = SELF.parent


def fetch(url, timeout=30, accept="application/vnd.github+json"):
    return urllib.request.urlopen(
        urllib.request.Request(url, headers={"User-Agent": "jinxed-updater", "Accept": accept}),
        timeout=timeout)


def latest_release(pre):
    try:
        with fetch(API_LATEST if not pre else API_LIST) as r:
            data = json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        if e.code in (403, 429):
            raise SystemExit("GitHub is rate-limiting this connection. Try again in a few minutes.")
        raise SystemExit("Could not read the latest release (HTTP %d)." % e.code)
    except (urllib.error.URLError, OSError, ValueError) as e:
        raise SystemExit("Could not reach GitHub: %s" % e)
    if isinstance(data, list):   # --pre: newest non-draft release, pre-releases included
        data = next((r for r in data if not r.get("draft")), None)
        if not data:
            raise SystemExit("No releases found.")
    return data


def is_py(path):
    return path.suffix.lower() == ".py"


def pick_asset(assets, target):
    """Choose the release file that matches the kind of launcher being updated."""
    if is_py(target):
        py = [a for a in assets if a["name"].lower().endswith(".py") and "updater" not in a["name"].lower()]
        for a in py:                                   # same name as the installed file
            if a["name"].lower() == target.name.lower():
                return a
        for a in py:                                   # any launcher script
            if "launcher" in a["name"].lower():
                return a
        return py[0] if len(py) == 1 else None
    for a in assets:
        if a["name"] == ASSET:
            return a
    for a in assets:
        n = a["name"].lower()
        if "updater" in n:   # never mistake the updater itself for the launcher
            continue
        if IS_WIN and n.endswith(".exe"):
            return a
        if not IS_WIN and "linux" in n and not n.endswith((".exe", ".md", ".zip", ".gz", ".txt", ".py")):
            return a
    return None


def find_target(arg):
    """The launcher you already have: compiled build first, then a launcher .py."""
    if arg:
        return Path(arg).expanduser().resolve()
    dirs = (HERE, Path.cwd(), Path.home() / "Downloads", Path.home() / ".local" / "bin")
    for d in dirs:
        if (d / ASSET).exists():
            return d / ASSET
    for d in dirs:
        found = [p for p in d.glob("jinxed_launcher*.py") if p.resolve() != SELF]
        if found:
            return max(found, key=lambda p: p.stat().st_mtime).resolve()   # newest copy
    return HERE / ASSET   # nothing installed yet: put it beside the updater


def sha256_of(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def download(asset, dest, as_py):
    sha = hashlib.sha256()
    total = int(asset.get("size") or 0)
    got = 0
    with fetch(asset["browser_download_url"], timeout=60, accept="application/octet-stream") as r, open(dest, "wb") as f:
        while True:
            chunk = r.read(1 << 16)
            if not chunk:
                break
            f.write(chunk)
            sha.update(chunk)
            got += len(chunk)
            if total:
                print("\r  downloading %3d%%" % (got * 100 // total), end="", flush=True)
    print()
    if total and got != total:
        raise RuntimeError("download is incomplete (%d of %d bytes)" % (got, total))
    want = asset.get("digest") or ""
    if want.startswith("sha256:") and want[7:].lower() != sha.hexdigest():
        raise RuntimeError("checksum does not match the one GitHub published")
    if as_py:   # must be real Python, not an error page
        try:
            compile(Path(dest).read_bytes(), asset["name"], "exec")
        except (SyntaxError, ValueError) as e:
            raise RuntimeError("downloaded launcher is not valid Python (%s)" % e)
    else:
        with open(dest, "rb") as f:
            if not f.read(4).startswith(MAGIC):
                raise RuntimeError("downloaded file is not a valid program")
    return sha.hexdigest()


def load_state():
    try:
        return json.loads(STATE.read_text())
    except (OSError, ValueError):
        return {}


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    force = "--force" in sys.argv
    rel = latest_release("--pre" in sys.argv)
    tag = rel.get("tag_name", "?")
    target = find_target(args[0] if args else None)
    asset = pick_asset(rel.get("assets", []), target)
    if not asset:
        raise SystemExit("Release %s has no file that matches %s." % (tag, target.name))

    print("Latest release: %s" % tag)
    print("Release file  : %s" % asset["name"])
    print("Launcher file : %s" % target)

    state = load_state()
    if target.exists() and not force:
        digest = (asset.get("digest") or "")
        same_file = digest.startswith("sha256:") and digest[7:].lower() == sha256_of(target)
        if same_file or state.get(str(target)) == tag:
            print("Already up to date.")
            return

    tmp = target.with_name(target.name + ".new")
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        download(asset, tmp, is_py(target))
        if target.exists():
            shutil.copymode(target, tmp)               # keep the launcher's permissions
            shutil.copy2(target, target.with_name(target.name + ".bak"))
        elif not IS_WIN and not is_py(target):
            tmp.chmod(0o755)
        if not IS_WIN and not is_py(target):
            tmp.chmod(tmp.stat().st_mode | 0o111)
        try:
            os.replace(tmp, target)
        except PermissionError:
            raise SystemExit("Could not replace the launcher. Close it and run the updater again.")
    except SystemExit:
        raise
    except PermissionError:
        raise SystemExit("No permission to write in %s." % target.parent)
    except (RuntimeError, urllib.error.URLError, OSError) as e:
        raise SystemExit("Update failed, your launcher was not changed: %s" % e)
    finally:
        if tmp.exists():
            tmp.unlink()

    try:
        state[str(target)] = tag
        STATE.parent.mkdir(parents=True, exist_ok=True)
        STATE.write_text(json.dumps(state, indent=1))
    except OSError:
        pass
    print("Updated to %s. Start the launcher as usual." % tag)


if __name__ == "__main__":
    try:
        main()
    except SystemExit as e:
        if e.code not in (None, 0):
            print(e.code)
        code = e.code
    else:
        code = 0
    if IS_WIN and len(sys.argv) == 1:   # double-clicked: keep the window open so the message can be read
        input("Press Enter to close...")
    sys.exit(0 if code in (None, 0) else 1)
