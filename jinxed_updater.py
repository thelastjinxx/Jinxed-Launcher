#!/usr/bin/env python3
"""Jinxed Updater - installs the newest Jinxed Launcher release when you run it.

Standard library only. Works on Windows and Linux.

    python jinxed_updater.py                 find the launcher next to this file and update it
    python jinxed_updater.py /path/to/file   update that exact launcher file
    python jinxed_updater.py --force         reinstall even if you are already on the newest build

Close the launcher before updating. The old file is kept as <name>.bak.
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
API = os.environ.get("JINXED_UPDATE_API", "https://api.github.com/repos/%s/releases/latest" % REPO)
IS_WIN = sys.platform == "win32"
ASSET = "Jinxed-Launcher-Windows.exe" if IS_WIN else "Jinxed-Launcher-Linux"
STATE = Path.home() / ".jinxed-launcher" / "installed_build.txt"   # remembers which build is installed
MAGIC = b"MZ" if IS_WIN else b"\x7fELF"                            # a real program, not an error page
HERE = Path(sys.executable if getattr(sys, "frozen", False) else __file__).resolve().parent


def fetch(url, timeout=30):
    return urllib.request.urlopen(
        urllib.request.Request(url, headers={"User-Agent": "jinxed-updater", "Accept": "application/vnd.github+json"}),
        timeout=timeout)


def latest_release():
    try:
        with fetch(API) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        if e.code in (403, 429):
            raise SystemExit("GitHub is rate-limiting this connection. Try again in a few minutes.")
        raise SystemExit("Could not read the latest release (HTTP %d)." % e.code)
    except (urllib.error.URLError, OSError) as e:
        raise SystemExit("Could not reach GitHub: %s" % e)


def pick_asset(assets):
    """The release file for this OS (build names change, so match on the file name)."""
    for a in assets:
        if a["name"] == ASSET:
            return a
    for a in assets:
        n = a["name"].lower()
        if IS_WIN and n.endswith(".exe"):
            return a
        if not IS_WIN and "linux" in n and not n.endswith((".exe", ".md", ".zip", ".gz", ".txt")):
            return a
    return None


def find_target(arg):
    if arg:
        return Path(arg).expanduser().resolve()
    for d in (HERE, Path.cwd(), Path.home() / "Downloads", Path.home() / ".local" / "bin"):
        if (d / ASSET).exists():
            return d / ASSET
    return HERE / ASSET   # nothing installed yet: put it beside the updater


def download(asset, dest):
    sha = hashlib.sha256()
    total = int(asset.get("size") or 0)
    got = 0
    with fetch(asset["browser_download_url"], timeout=60) as r, open(dest, "wb") as f:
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
    want = (asset.get("digest") or "")
    if want.startswith("sha256:") and want[7:].lower() != sha.hexdigest():
        raise RuntimeError("checksum does not match the one GitHub published")
    with open(dest, "rb") as f:
        if not f.read(4).startswith(MAGIC):
            raise RuntimeError("downloaded file is not a valid program")


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    force = "--force" in sys.argv
    rel = latest_release()
    tag = rel.get("tag_name", "?")
    asset = pick_asset(rel.get("assets", []))
    if not asset:
        raise SystemExit("Release %s has no file for this system." % tag)

    target = find_target(args[0] if args else None)
    installed = STATE.read_text().strip() if STATE.exists() else None
    print("Latest release: %s" % tag)
    print("Launcher file : %s" % target)
    if target.exists() and installed == tag and not force:
        print("Already up to date.")
        return

    tmp = target.with_name(target.name + ".new")
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        download(asset, tmp)
        if not IS_WIN:
            tmp.chmod(0o755)
        if target.exists():
            shutil.copy2(target, target.with_name(target.name + ".bak"))
        os.replace(tmp, target)
    except PermissionError:
        raise SystemExit("Could not replace the launcher. Close it and run the updater again.")
    except (RuntimeError, urllib.error.URLError, OSError) as e:
        raise SystemExit("Update failed, your launcher was not changed: %s" % e)
    finally:
        if tmp.exists():
            tmp.unlink()

    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(tag)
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
