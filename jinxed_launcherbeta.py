#!/usr/bin/env python3
"""Jinxed Launcher - a performance-focused Minecraft Java launcher for Linux and Windows (dark mode).

Standard library only. The window needs Tkinter (Linux: sudo apt install python3-tk;
Windows: it is included with the python.org installer).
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
import struct
import subprocess
import sys
import threading
import time
import uuid
import webbrowser
import zipfile
import urllib.error
import urllib.parse
import urllib.request
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

try:
    import tkinter as tk
    from tkinter import filedialog, messagebox, ttk
except ImportError:
    sys.exit("Tkinter is missing. " + ("Reinstall Python from python.org and keep 'tcl/tk and IDLE' ticked."
                                       if sys.platform == "win32" else "Install it with:  sudo apt install python3-tk"))

IS_WIN = sys.platform == "win32"
OS_NAME = "windows" if IS_WIN else ("osx" if sys.platform == "darwin" else "linux")   # names Mojang's rules use
NOWIN = {"creationflags": 0x08000000} if IS_WIN else {}   # CREATE_NO_WINDOW: no console window flashing up

APP_VER = "0.6"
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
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
QmCC
"""
FONT_B64 = """
T1RUTwAKAIAAAwAgQ0ZGINL5TsYAAAhsAAAgrkdTVUIAAQAAAAArkAAAAApPUy8yaUyRQwAAARAAAABgY21hcCP1/PsAAATcAAAD
bmhlYWQOhE/8AAAArAAAADZoaGVhBwoDvgAAAOQAAAAkaG10eJSwAAAAACkcAAACdG1heHAAnVAAAAABCAAAAAZuYW1llHK1RQAA
AXAAAANscG9zdP+4ADIAAAhMAAAAIAABAAAAAQAAYQCTmV8PPPUAAwPoAAAAANYmBpQAAAAA1iYGlAAA/zgDIAK8AAEAAwACAAAA
AAAAAAEAAAPo/zgAAAOEAAAAZAMgAAEAAAAAAAAAAAAAAAAAAACdAABQAACdAAAABAKTArwABQAIAooCWAAAAEsCigJYAAABXgAy
ASwAAAAACAAAAAAAAAAAAAADAAAAAAAAAAAAAAAAVUtXTgCgACAmZgMg/zgAyAPoAMgAAAABAAAAAAH0ArwAAAAgAAAAAAAUAPYA
AQAAAAAAAAAhAAAAAQAAAAAAAQAJACEAAQAAAAAAAgAEACoAAQAAAAAAAwAZAC4AAQAAAAAABAAOAEcAAQAAAAAABQA8AFUAAQAA
AAAABgAOAJEAAQAAAAAACAAQAJ8AAQAAAAAACQAMAK8AAQAAAAAADQAXALsAAwABBAkAAABCANIAAwABBAkAAQASARQAAwABBAkA
AgAIASYAAwABBAkAAwAyAS4AAwABBAkABAAcAWAAAwABBAkABQB4AXwAAwABBAkABgAcAfQAAwABBAkACAAgAhAAAwABBAkACQAY
AjAAAwABBAkADQAuAkhDb3B5cmlnaHQgqSAyMDE3IGJ5IEphY29iIERlYm9uby5NaW5lY3JhZnRCb2xkMS4wMDA7VUtXTjtNaW5l
Y3JhZnQtQm9sZE1pbmVjcmFmdCBCb2xkVmVyc2lvbiAxLjAwMDtQUyAwMDEuMDAwO2hvdGNvbnYgMS4wLjg4O21ha2VvdGYubGli
Mi41LjY0Nzc1TWluZWNyYWZ0LUJvbGRKREdyYXBoaWNzIEZvbnRzSmFjb2IgRGVib25vRnJlZSBmb3IgQ29tbWVyY2lhbCBVc2UA
QwBvAHAAeQByAGkAZwBoAHQAIACpACAAMgAwADEANwAgAGIAeQAgAEoAYQBjAG8AYgAgAEQAZQBiAG8AbgBvAC4ATQBpAG4AZQBj
AHIAYQBmAHQAQgBvAGwAZAAxAC4AMAAwADAAOwBVAEsAVwBOADsATQBpAG4AZQBjAHIAYQBmAHQALQBCAG8AbABkAE0AaQBuAGUA
YwByAGEAZgB0ACAAQgBvAGwAZABWAGUAcgBzAGkAbwBuACAAMQAuADAAMAAwADsAUABTACAAMAAwADEALgAwADAAMAA7AGgAbwB0
AGMAbwBuAHYAIAAxAC4AMAAuADgAOAA7AG0AYQBrAGUAbwB0AGYALgBsAGkAYgAyAC4ANQAuADYANAA3ADcANQBNAGkAbgBlAGMA
cgBhAGYAdAAtAEIAbwBsAGQASgBEAEcAcgBhAHAAaABpAGMAcwAgAEYAbwBuAHQAcwBKAGEAYwBvAGIAIABEAGUAYgBvAG4AbwBG
AHIAZQBlACAAZgBvAHIAIABDAG8AbQBtAGUAcgBjAGkAYQBsACAAVQBzAGUAAAADAAAAAwAAASIAAQAAAAAAHAADAAEAAAEiAAAB
BgAAAAAAAAAAAAAAeAAAAHgAAAAAAAAAAAAAAAAAAAAAAAB4YHZne4qVd2prZn5dcFxoUlNUVVZXWFlaW15fgoCBYpQBBQYICQoL
DA0ODxAREhQWFxgZGhsdHh8gIW5pb5pzACIoKSssLzAxMjU2Nzg5O0FCQ0RFRktMTU5QbJlthQACAwcAEwAcIyUkAAAmKgAALS4z
ADQAOjw/PT4AR0pISQAAeX2XZZYAmAAAAAAABBWHgwAAAAAAiAAAAAAAUSdAY2GGiXyEAHR1AAAAAAAAAAByAAAAAH8ATwAAAAAA
AAAAZAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAnAAAAAAEAkwAAABYAEAABQAYAC8AQwBPAFUAXwBlAGkAbwB1AH4ApACnAK4A
sQC4ALsAvwDHANEA2ADcAOIA5wDrAO4A9AD8AP8BkgOpIBQgIiIRIhoiHiJIIwImPCZAJkImYCZjJmb//wAAACAAMABEAFAAVgBh
AGYAagBwAHYAoQCnAKsAsQC2ALsAvwDEANEA2ADcAOAA5QDqAO0A8QD2AP8BkgOpIBQgIiIRIhoiHiJIIwImOiZAJkImYCZjJmX/
/wAAAAAAAP/GAAAAAP/JAAD/0QAAAAD/8AAA/9IAAP+6/6QAAP9C/z3/QAAAAAD/Q/9GAAAAAP9Q/ur8qOBe4EPed95v3mnePN2Z
2lHaTtpN2jDaLtotAAEAWAB2AJwAAACwAMIAAADIAAAA0ADgAAAA5AAAAOgAAAAAAOgAAAAAAAAA6ADsAAAAAADsAPIAAAAAAAAA
AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAHgAYAB2AGcAewCKAJUAdwBqAGsAZgB+AF0AcABcAGgAUgBTAFQAVQBWAFcAWABZ
AFoAWwBeAF8AggCAAIEAYgCUAAEABQAGAAgACQAKAAsADAANAA4ADwAQABEAEgAUAB0AHgAfACAAIQBuAGkAbwCaAHMAIgAoACkA
KwAsADUANgA3ADgAOQA7AEsATABNAE4AUABsAJkAbQCFAGEAeQB9AHoAdACGAHEAmACWAGQAnAACAAMABAAHACUAIwAkACYAJwAq
ADoAPwA8AD0APgB/AEAASgBHAEgASQAAAAMAAAAAAAD/tQAyAAAAAAAAAAAAAAAAAAAAAAAAAAABAAQCAAEBAQ9NaW5lY3JhZnQt
Qm9sZAABAQEi+A8A+CsB+CwC+BQEi/tc+bT5UAUcBQQPHAYfEZwcHMUSABIBAQgPGiIrMjs/Qk5UWV1iaW6ToXVuaTAzQTl1bmkw
MEFEYXBwcm94ZXF1YWxpbmZpbml0eXNtaWxlZmFjZXJhZGljYWxzdW1tYXRpb25tYWxlc3VuaW52c21pbGVmYWNlZmVtYWxlc3Bh
ZGVjbHViaGVhcnRkaWFtb25kaG91c2VDb3B5cmlnaHQgXChjXCkgMjAxNyBieSBKYWNvYiBEZWJvbm8uTWluZWNyYWZ0IEJvbGQA
fwIAAQAFACUAKgAuADIANgA+AEIASABPAFQAWABcAGYAbAB6AH4AggCFAJkAnQChAKUArACxALUAuQDAAMUAyQDOANIA1QDcAOIA
5gDzAPcA+wD+AQsBFgEbASABKQEyATgBPAFBAUYBSgFOAVIBWgFeAWgBbwF1AXwBgQGSAZoBogGnAasBtQG6AcABxQHMAdAB3wHj
AecB7gHzAfkB/QICAgYCCgIOAhECGAIbAh8CJgItAjICNwI7Aj8CSwJUAlgCXgJjAmgCbgJ2AnsCgAKHAowCkQKVAp4CqAKuArIC
ugLDAsoCzwLWAtsC4QLnAusC7wLzAvgC/QMBAwYDCwMPiyAKC2wd91zvAYv3XPdc91wlCvwkFvdcJycnJwacHRX7XFUKKR11HQsn
JAoLiysdC4EKBg4Bi/dcA/dcCzAdMh0V+1wiHQv8JFsd+1wL/OxTHQs5Cu8LJ0UKC++L7xLv74v3XAstCvfAIQqL74vvi++L74vv
Eu/vC/tcJws0CgcLFSUdBxNWbR3vBxOukAr7XAT7wPtcZh07HQYLOh0nC++NHQs1HfwkWwoL7+82HQv3XDIKJ/fAC/tc+1w/HQst
HYvvC+9nCgv7XPdcCxVKHQsnOR3vhR38JAYLmArvJwcLdAoHCyD3XPdcSR37XPfABg7vjQoLJyfvC+8yCovvi++L74vvi++L7wsB
jAoD98BUHfvACz4d91wL91zv7wv4JD0d+1z7XAsmCovvi++L7wsDKQonJwtJCgcLhh347AuZHXUdC4kdBwtxHQYL+CQVCycV/IiI
HQcOJ/tcC34KE5ZCHROu7wuLfApfHe8LPwrv7xIL7+/v7+/vC/tc+CQL7xLv7/dc91wTuPjscQr7XAv7XP1QhB0GDu8B91z3XAML
+Ih7HQvv+IgLXQp0CieNChOUCz8Ki+8LJB0S7+8L91z3wAsoChNY+IgL98AHDu+L74vvi/dci++L74vvCzcdRx3vJh0LJycnJycn
C/dcNh0Li+/3XO8LiR0nC+/vjAoLeB3vCxV6Cgsn+OwL7wYOix3v91zvCydyHfwk7wsV+8A6HQYLhItgHe8BC+8n91wL+1z7XAue
HScL98AVCxO47/yI/VD3XPgkC/dcA/gkgR0nC4uGCguL74vvJwueHftcC3EK/CQL91zvi+8Li++LbQon7wtrCnkKCycKewoL7wGL
+OwDCxOtAO8L91z4iAvvVAoLewrv7wGL91wL74v3XIvvEu/vC3kK+CQHDvtcBws6HQcTXu/vC++L91yL7+/vC5sK/OzvJwuWHXoK
C++Lmh2L7wvv7+9HHe8GE6oAC+8GE5JACxU1CgvvnAoLJ0IKC+9bCu8L91wn7wvvngoL91z7wAvv91wDC+8n7wsBACIAAK0AAK8A
AIoAACMBALEAACUKALoAADAAAI0AADEFAMMAADcEAEIAAMgBAMsBAJAAAEMBAM4AAEUBANABAEcDANMBAEsEANcAAFAAANgDAJMA
AFEFAN4DAFcDAOMAAFsAAYcAABEJAA8AAA0AABsBAAIAAGAAACAAAHsAAHIAAHQAAAsAAAQAABAAAD0AAAkBAFwAAF4AADwAAD4A
AA4AAYgAAIkAAEAAAGoAAHgAAAMAAGgAAAEAAGEAAGcAAAUAAGUAAGIAAAwAAJ8AAB4BAB0AAJwAAYkAAF8AAJcAAYoAAY0AAYwA
AAYAAYsAAZAAAY8AAZEAAY4AAZIDACEAAAcAAHMAAGYAAKUAAF0AAD8AAZYAAIUAAJ0CAAEABAAcAE4AcgCNAJ8AwQDdAP8BGAEr
AUsBUQFmAYEB0AHlAfACAQIhAjECMwJLAmcChQK6As8C3gL5AxkDKwNmA5ED3wP4BBsETQRzBI4ErwTNBPQFFAUzBUQFZwV6BZYF
twXLBdwF7QX8BhYGRAZRBl8GagaDBqMG0AbwBxYHPQeAB5wHvwfhCAMIHQglCDYIZwh0CIQIsQjGCPwJFwk2CVYJcgl0CYsJ0AoL
Cj4KbQqpCtULBQs6C0oLVgtlC3sLjguaC+IMKAwqDCwMUwxsDLUM/A02DVwNjQ27Dc4N4w3lDe8N8Q33DggOGA49DloOXA6IDpsO
1Q8ADygPPg9SD2EPuBAPECkQaxCXEKoQ2hEJESsRmBHpEjoSyhMKE0QTbBOQE8IT4RQGFD0UZxSVFPEVBRUpFUwVaPwrDvgk7+/v
AYv3XPdc91xOHfzshB347AcnHffA7+/vi+8SIB0TuPjsWQoHE9gnjR0TuDQKJyf8iPdc98CcHYgdJ+8HVh1wHRPYRR0OUQrv7xKL
91yOChPo+CRPHRP0bwoVVgonJ/wkIAo+HfgkBycdi1QK7++GHfgkJwr3XJYK/Oz47O/7XPfAmx0OYh2L7xKL91xXHfyI/VD4iDMd
i++LVAo6ChOsWAoTnFYKJyf8iO9EChNcOB0TnFYdmgoHDvtc7+/v+CQ6ChPsWAoT3FYKJyf8iO9XCpoKBw6LYB3vAYv3XPdc7wMi
Cu/8iP1Q+IhsCvtc/IgV+1z4iCEKi1QK7+/vgwr4JO/87P1Q+OxWCp0K73oKDoodA/jscQr87JEK7/tc7/gkBg6LVArv7+8B7+92
Cu8ViAqWCvyI7yd7Cu/4JPvAJ0MdDkwdPh1dHXcdnR33wO8V+Ijv7/wkJ5YK+CQyCovvRgoTsPjscQr7XPzsegoTcDEdE7An+CRH
HYwKi++L74vvi+8Si0sdi+8TABMV+IhmChMtOB0TFScHExYnBhMuggoTFfdc+1z9UI0KEy57CgcTTicHE03vBhOt+8BkHScHE03v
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
HQcT4HodJ1sKnh1VCve5J+/3XEsdAWQdA/lQVB37XHAKdAorCid5HXodJ1sK7ydVCve5i/lQ/CT3wBLv91yL74v3XBMAE2j47EkK
J+/7XC8KJwcTkHod7+8GE0jv7++JHQYO97n3wO8B98DvA/jsVB3vJ+8n7ycnah3vfwrv7++THfe5i4kd7+8Bi/dcnQoD+Oz47BWW
CvyIUR2ICgf8iBb3wEUKBg6DHe/vEu/vi20KE51fHe/vBhOa+1zv74AdJycnhwonBxOtJwYTTTgKE61bCu8nB/vAFu/vJwcO+B33
wHMd91wTvPm0cQr9UAYTXDgKE7wnnB33XPjs7/zsjQr87FQdax0OMwr3XO8Tq4BoCvyIBhOVgCsKKgoTq4A3HQcTU4BwCm4KE6uA
Qx0nBPdcJ3oKDkEKEovvjwoTmoD3XFQdE6qA+1zv7wcTqYDvBhOZgO/v7wcTmoD8JCcGE1mAbwoVJwYTlYCCChNUgO8HE1qAJ/dc
RQoGE1SA7wYTpYAnewonB+97HRNqgPvA72Yd+2OMClQKJh35UJYdXgr7wPdcZh34JDwdE6j4iGYKE2jvBxNQJ2QKBhNoJwYTqCMd
E2hFHROoQB1sHRLv74v3XIvvE+hfHe8HE9AnZAoGE+gnLB347PfABjQdDoT7XO+L7xJ+ChNg+CQWegoToCf7XDodBxNgRx0eoDf/
DAmLDAv5UBT4jxWcEwB/AgABAAgADAARABUAGgAlAC4AMgA7AEAARABIAE4AVABdAGEAaQBxAHQAewB/AIQAjQCSAJcAnACgAKUA
qwCvALMAtwDBAMYAygDRANYA2gDkAOkA7gDyAPYA/gELARQBGQEgAScBKwEvATQBOAE9AUEBTgFVAVoBYAFkAWsBcwF4AXwBigGX
AaABpQGpAa0BsQG2AbsBwQHHAcwB0QHXAdsB4AHlAekB8wH7Af8CAwILAg8CEwIYAhwCIAInAiwCMgI2AjsCQQJFAkoCTgJTAlgC
XQJiAmkCcAJ5An0CgQKKAo8ClQKaAp0CoAKmAqsCsQK1AroCvgLDAsgCzQLSAtb3XPdc91wL91wGDviIJwoLLwoHCycnjQoLTh38
iO8n+CRsCguL74v3XIuLHQv47BULi+8Si/dcfgoLIgpWCgsrCgcLJ0YdCygdWwoGDjUKFftcC18KB/tc+8AyHSwd7wuL7xLv734K
CxVWCjYKBycd7wcOi++L7y8dC2QK7wv7XPvACycn+8BRHVMKCwEgHQMLQgrvBwvvi+/vC+8wCgs3CvjsC/dcBvtcC1YKBwsVKh0L
i2oKC4tgHe8B7+/3XAskHYvvCydWHQvoMwqLhAoLJ/gkBwsn+8ALi+8S7+/3XPdcC3sKNwoLgwr7XAtZCicLbx0GC2UdVB0TuO8L
NwqIChXv/Ij8iPdcC/fAUB34JBWSCmMdi+8L/CQ1HfvAC/fANQrvBwtLHe8L70UdC/gk91wL7/fAC+/v73Id7/wkCzUd+1w6He/v
bwpWHQv4JPiIWgoLeAr7XAsV91yeCgsn+IgLBjAdFXUKCwcTlCcGE6wLPAonFQsniAoL+1w6HQcTTO8HE0qHCguYHfjs91z7XFYd
7wYL+OwE98B0CgYL+VB2HQvvMB0L7ycyCviIFQs7CnEKC/dchR0LJwYTrQAL74wKi+8L91xTCgvvYB0HC/dcJ/dcC3AKBwv3wPtc
C+/v7ycL+VAVCycHE1rvBxNkdB2PCu/vEu/vC+/7wAsiHScL91z3XAP3XAuFCgcLJwrvC/wk91wL+1wGC/gk7wvv7+/vXh0L+Oxj
Cgv3XO8TAAsneh0L+1xGHQv7XO/3XAsnJwcLJh0nCgvvfh0L91x5HQvvEwAAC+8GE6oL+Ij4JAvvEoIdEwAL+OxxCnkdC/jscQr8
7PtcC4v3wAv3XAcLi/dci/dcEwALi+8kHQsnFoEKBgv9UGsKCyodDhVAHScGE5MACxOUgO8L7/yIJycL70sdC/jsZgoLeR0VC/iI
91wL+Oz7XAv8JCfvC/fA91wL7ycGCwAAAGQAAAK8AAACvAAAArwAAAK8AAACvAAAArwAAAK8AAACvAAAArwAAAK8AAACvAAAArwA
AAH0AAACvAAAArwAAAK8AAACvAAAArwAAAK8AAACvAAAArwAAAK8AAACvAAAArwAAAK8AAACvAAAArwAAAK8AAACvAAAArwAAAK8
AAACvAAAArwAAAK8AAACvAAAArwAAAK8AAACvAAAArwAAAK8AAACvAAAArwAAAK8AAACvAAAArwAAAK8AAACWAAAArwAAAK8AAAB
LAAAAZAAAAH0AAACvAAAAlgAAAGQAAACvAAAArwAAAK8AAACvAAAArwAAAK8AAACvAAAArwAAAK8AAACvAAAArwAAAK8AAACvAAA
AfQAAAK8AAACvAAAArwAAAK8AAACvAAAArwAAAK8AAACvAAAArwAAAK8AAACvAAAArwAAAK8AAACvAAAArwAAAK8AAACvAAAArwA
AAK8AAACvAAAArwAAAK8AAABLAAAASwAAAEsAAABLAAAASwAAAEsAAACvAAAArwAAAGQAAABkAAAAlgAAAK8AAACvAAAArwAAAJY
AAACWAAAAlgAAAJYAAAB9AAAAfQAAAK8AAABkAAAArwAAAK8AAACvAAAArwAAAJYAAABkAAAAZAAAAJYAAAB9AAAArwAAAK8AAAC
vAAAArwAAAK8AAACvAAAAlgAAAJYAAACvAAAAyAAAAMgAAACvAAAA4QAAAK8AAADhAAAArwAAAOEAAADhAAAA4QAAAK8AAADhAAA
AyAAAAMgAAADIAAAAyAAAAMgAAACvAAAA4QAAAK8AAACvAAAASwAAAK8AAACvAAAAfQAAAABAAAAAAAAAAAAAA==
"""

def ensure_font():
    """Writes the bundled 'Minecraft' bold font and registers it so Tk can use it by name.
    Falls back to a normal system font if anything goes wrong (e.g. fontconfig missing)."""
    fallback = "Consolas" if IS_WIN else "DejaVu Sans Mono"
    try:
        ROOT.mkdir(parents=True, exist_ok=True)
        data = base64.b64decode(FONT_B64)
        dest = ROOT / "Minecraft-Bold.otf"
        if not dest.exists() or dest.stat().st_size != len(data):
            dest.write_bytes(data)
        if IS_WIN:
            import ctypes
            FR_PRIVATE = 0x10   # this process only: no admin needed, nothing added to the system font list
            if not ctypes.windll.gdi32.AddFontResourceExW(str(dest), FR_PRIVATE, 0):
                return fallback
        else:
            fonts_dir = Path.home() / ".local" / "share" / "fonts"
            fonts_dir.mkdir(parents=True, exist_ok=True)
            user_copy = fonts_dir / dest.name
            if not user_copy.exists() or user_copy.stat().st_size != len(data):
                user_copy.write_bytes(data)
                subprocess.run(["fc-cache", "-f", str(fonts_dir)], capture_output=True, timeout=30)
        return "Minecraft"   # the family shared by all weights; only Bold is bundled, so this is the bold face
    except Exception:
        return fallback


FONT = ensure_font()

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
    "hue": 350, "hue2": 50, "hide_logs": False, "version": "1.21.11", "loader": "fabric", "snapshots": False,
    "profile": "Balanced", "ram": 4096, "java": "", "jvm_args": "", "gamemode": True, "gpu": False,
    "opt_sel": [m[0] for m in OPT_MODS], "installed": {}, "ms_client_id": "",
    "account": {"type": "offline", "name": "Player"},
    "instance": "Default", "instances": {},
    "installed_packs": {}, "pack_any_version": False,
}


def sys_ram_mb():
    if IS_WIN:
        try:
            import ctypes

            class MEMSTATUS(ctypes.Structure):
                _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                            ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                            ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                            ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                            ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]
            st = MEMSTATUS()
            st.dwLength = ctypes.sizeof(st)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(st)):
                return int(st.ullTotalPhys // (1024 * 1024))
        except Exception:
            pass
        return 8192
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
    if cfg.get("gpu") and not IS_WIN:   # Windows picks the GPU per program in Settings > Graphics instead
        if os.path.exists("/proc/driver/nvidia"):
            env.update({"__NV_PRIME_RENDER_OFFLOAD": "1", "__GLX_VENDOR_LIBRARY_NAME": "nvidia"})
        else:
            env["DRI_PRIME"] = "1"
    return env


def apply_video(profile):
    GAME.mkdir(parents=True, exist_ok=True)
    f = GAME / "options.txt"
    lines = f.read_text(encoding="utf-8", errors="replace").splitlines() if f.exists() else []
    if f.exists() and not (GAME / "options.txt.bak").exists():
        shutil.copy(f, GAME / "options.txt.bak")
    d = dict(VIDEO[profile])
    out = []
    for ln in lines:
        k = ln.split(":", 1)[0]
        out.append(("%s:%s" % (k, d.pop(k))) if k in d else ln)
    out += ["%s:%s" % kv for kv in d.items()]
    f.write_text("\n".join(out) + "\n", encoding="utf-8")


def ensure_icon():
    ROOT.mkdir(parents=True, exist_ok=True)
    p = ROOT / "icon.png"
    p.write_bytes(base64.b64decode(ICON_B64))
    return p


def ensure_ico():
    """Windows shortcuts need an .ico; a PNG can be stored inside one (Windows Vista and newer)."""
    ROOT.mkdir(parents=True, exist_ok=True)
    png = base64.b64decode(ICON_B64)
    w, h = struct.unpack(">II", png[16:24])
    ico = (struct.pack("<HHH", 0, 1, 1)
           + struct.pack("<BBBBHHII", w if w < 256 else 0, h if h < 256 else 0, 0, 0, 1, 32, len(png), 22) + png)
    p = ROOT / "icon.ico"
    p.write_bytes(ico)
    return p


def _install_shortcut_windows():
    ico = ensure_ico()
    start = Path(os.environ.get("APPDATA", str(Path.home()))) / "Microsoft" / "Windows" / "Start Menu" / "Programs"
    start.mkdir(parents=True, exist_ok=True)
    lnk = start / "Jinxed Launcher.lnk"
    exe = Path(sys.executable)
    target = exe.with_name("pythonw.exe") if exe.with_name("pythonw.exe").exists() else exe   # pythonw = no console window
    script = Path(__file__).resolve()

    def q(s):
        return str(s).replace("'", "''")

    ps = ROOT / "make_shortcut.ps1"
    ps.write_text(
        "$s = (New-Object -ComObject WScript.Shell).CreateShortcut('%s')\n$s.TargetPath = '%s'\n"
        "$s.Arguments = '\"%s\"'\n$s.WorkingDirectory = '%s'\n$s.IconLocation = '%s'\n"
        "$s.Description = 'Performance-focused Minecraft launcher'\n$s.Save()\n"
        % (q(lnk), q(target), q(script), q(script.parent), q(ico)), encoding="utf-8-sig")
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(ps)],
                           capture_output=True, text=True, timeout=60, **NOWIN)
    finally:
        ps.unlink(missing_ok=True)
    if r.returncode != 0 or not lnk.exists():
        raise RuntimeError((r.stderr or r.stdout or "PowerShell could not create the shortcut").strip())
    return lnk


def install_shortcut():
    """Adds Jinxed Launcher (with its icon) to the app menu (Linux) or the Start Menu (Windows)."""
    if IS_WIN:
        return _install_shortcut_windows()
    icon = ensure_icon()
    d = Path.home() / ".local" / "share" / "applications"
    d.mkdir(parents=True, exist_ok=True)
    f = d / "jinxed-launcher.desktop"
    f.write_text("[Desktop Entry]\nName=Jinxed Launcher\nComment=Performance-focused Minecraft launcher\n"
                 "Exec=python3 \"%s\"\nIcon=%s\nType=Application\nTerminal=false\nCategories=Game;\n"
                 "StartupWMClass=Jinxed\n" % (Path(__file__).resolve(), icon))
    return f


def load_cfg():
    cfg = json.loads(json.dumps(DEFAULT_CFG))
    try:
        cfg.update(json.loads(CFG.read_text(encoding="utf-8")))
    except Exception:
        pass
    return ensure_instances(cfg)


def save_cfg(cfg):
    ROOT.mkdir(parents=True, exist_ok=True)
    CFG.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
    try:
        os.chmod(CFG, 0o600)  # holds login tokens (on Windows this has no effect; the profile folder is private anyway)
    except OSError:
        pass


# ── instances: each has its own version, loader, mods, saves, RAM and JVM args.
# The active instance's settings live in the normal top-level cfg keys, so the rest of the
# launcher works unchanged; switching swaps them in and out of cfg["instances"].
INST_KEYS = ("version", "loader", "installed", "installed_packs", "ram", "jvm_args", "profile")


def instance_dir(name):
    return DEFAULT_GAME if name == "Default" else INSTANCES / name


def use_instance(name):
    global GAME
    GAME = instance_dir(name)


def ensure_instances(cfg):
    insts = cfg.setdefault("instances", {})
    insts.setdefault("Default", {})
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
    if name.endswith(".") or name.upper() in ("CON", "PRN", "AUX", "NUL") or re.fullmatch(r"(COM|LPT)[1-9]", name.upper()):
        return "That name is reserved by Windows. Pick another"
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
    mark = "x" if h.get("slug") in installed or h.get("project_id") in installed else " "
    return "%s %-26.26s %6s  %s" % (mark, h.get("title", "?"), fmt_count(h.get("downloads", 0)),
                                    (h.get("description") or "")[:70])


def crash_summary(code, game_dir, since):
    """Short explanation after the game exits with an error."""
    lines = ["Game crashed (exit code %s)." % code]
    reports = sorted(glob.glob(str(game_dir / "crash-reports" / "*.txt")), key=os.path.getmtime)
    if reports and os.path.getmtime(reports[-1]) >= since - 5:
        try:
            desc = next((ln.strip() for ln in open(reports[-1], encoding="utf-8", errors="replace") if ln.startswith("Description:")), "")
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
            if o.get("name") not in (None, OS_NAME):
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
        out = subprocess.run([path, "-version"], capture_output=True, text=True, timeout=20, **NOWIN).stderr
    except Exception:
        return None
    m = re.search(r'version "(\d+)(?:\.(\d+))?', out)
    if not m:
        return None
    a = int(m.group(1))
    return int(m.group(2)) if a == 1 and m.group(2) else a


def split_args(s):
    """Splits the 'Extra JVM args' box like a shell would (on Windows backslashes stay as they are)."""
    if not IS_WIN:
        return shlex.split(s)
    out, cur, quote, started = [], [], None, False
    for ch in s:
        if quote:
            if ch == quote:
                quote = None
            else:
                cur.append(ch)
        elif ch in "\"'":
            quote, started = ch, True
        elif ch.isspace():
            if started or cur:
                out.append("".join(cur))
                cur, started = [], False
        else:
            cur.append(ch)
    if started or cur:
        out.append("".join(cur))
    return out


def java_candidates():
    if not IS_WIN:
        return sorted(glob.glob("/usr/lib/jvm/*/bin/java"))
    out = []
    home = os.environ.get("JAVA_HOME")
    if home:
        out.append(os.path.join(home, "bin", "java.exe"))
    for var in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"):
        base = os.environ.get(var)
        if not base:
            continue
        for pat in ("Java/*/bin/java.exe", "Eclipse Adoptium/*/bin/java.exe", "Microsoft/jdk-*/bin/java.exe",
                    "Zulu/*/bin/java.exe", "Amazon Corretto/*/bin/java.exe", "BellSoft/*/bin/java.exe",
                    "Semeru/*/bin/java.exe", "Programs/Eclipse Adoptium/*/bin/java.exe",
                    "Android/Android Studio/jbr/bin/java.exe"):
            out += sorted(glob.glob(os.path.join(base, pat)))
    appdata, local = os.environ.get("APPDATA"), os.environ.get("LOCALAPPDATA")
    if appdata:   # Java that the official Minecraft launcher already downloaded
        out += sorted(glob.glob(os.path.join(appdata, ".minecraft", "runtime", "*", "*", "*", "bin", "java.exe")))
    if local:
        out += sorted(glob.glob(os.path.join(local, "Packages", "Microsoft.4297127D64EC6_8wekyb3d8bbwe", "LocalCache",
                                             "Local", "runtime", "*", "*", "*", "bin", "java.exe")))
    return out


def find_java(required, configured=""):
    cands = [configured] if configured else []
    cands += java_candidates()
    w = shutil.which("java")
    if w:
        cands.append(w)
    for c in cands:
        mj = java_major(c)
        if mj and mj >= required:
            return c
    n = max(required, 17)
    raise RuntimeError("Java %d or newer not found. Install it with:  %s" % (
        required, ("winget install EclipseAdoptium.Temurin.%d.JDK" if IS_WIN else "sudo apt install openjdk-%d-jre") % n))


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
            log("Refreshing Microsoft login...")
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
        self.log("Downloading %d %s..." % (len(todo), label))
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
        data = json.loads((MC / "versions" / vid / (vid + ".json")).read_text(encoding="utf-8"))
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
                    pj.write_text(json.dumps(prof), encoding="utf-8")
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
            nat = lib.get("natives", {}).get(OS_NAME)
            if nat:
                c = dl.get("classifiers", {}).get(nat.replace("${arch}", "64"))
                if c:
                    tasks.append((c["url"], MC / "libraries" / c["path"], c.get("sha1")))
        self.fetch_all(tasks, "libraries")

        # assets
        ai = m["assetIndex"]
        ip = MC / "assets" / "indexes" / (ai["id"] + ".json")
        download(ai["url"], ip, ai.get("sha1"))
        objs = json.loads(ip.read_text(encoding="utf-8"))["objects"]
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
        sep = os.pathsep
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
                nat = lib.get("natives", {}).get(OS_NAME)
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
                 + jvm_flags(cfg.get("profile", "Balanced"), jv) + split_args(cfg.get("jvm_args", "")))
        cmd = [java] + extra + jvm + [m["mainClass"]] + game
        if cfg.get("gamemode") and not IS_WIN and shutil.which("gamemoderun"):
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



def gradient_colors(h1, h2, n):
    """n hex colours blending the accent colour at hue h1 into the one at hue h2 (short way round the wheel)."""
    d = ((h2 - h1 + 180) % 360) - 180   # shortest signed distance, so the gradient never goes the long way around
    return [palette(h1 + d * i / max(1, n - 1))["accent"] for i in range(n)]


class GradientBar(tk.Canvas):
    """Non-interactive strip showing (or decorating with) the gradient between two accent hues."""
    def __init__(self, master, T, hue1, hue2, height=22, bg=None):
        super().__init__(master, height=height, bg=bg or T["bg"], highlightthickness=0)
        self.hue1, self.hue2 = hue1, hue2
        self.bind("<Configure>", lambda e: self.draw())

    def set_hues(self, hue1, hue2):
        self.hue1, self.hue2 = hue1, hue2
        self.draw()

    def draw(self):
        self.delete("all")
        w, h = self.winfo_width(), self.winfo_height()
        if w < 8:
            return
        n = max(2, int(w / 4))
        cols = gradient_colors(self.hue1, self.hue2, n)
        for i, col in enumerate(cols):
            self.create_rectangle(i * w / n, 0, (i + 1) * w / n + 1, h, outline="", fill=col)


class Avatar(tk.Canvas):
    """Small circular avatar showing the account's initial, tinted with the accent colour."""
    def __init__(self, master, T, letter, size=34):
        super().__init__(master, width=size, height=size, bg=T["panel"], highlightthickness=0)
        self.T, self.letter, self.size = T, letter, size
        self.draw()

    def draw(self):
        self.delete("all")
        s = self.size
        self.create_oval(1, 1, s - 1, s - 1, fill=self.T["accent"], outline="")
        self.create_text(s / 2, s / 2, text=self.letter, fill="#ffffff", font=(FONT, 12, "bold"))


class HeroCard(tk.Canvas):
    """Big banner: a two-colour gradient background, a title/subtitle, and a PLAY button."""
    def __init__(self, master, T, hue1, hue2, title, subtitle, button_text, on_play, height=180):
        super().__init__(master, height=height, bg=T["bg"], highlightthickness=0, cursor="hand2")
        self.T = T
        self.hue1, self.hue2 = hue1, hue2
        self.title, self.subtitle, self.button_text = title, subtitle, button_text
        self.on_play = on_play
        self._btn_box = (0, 0, 0, 0)
        self.bind("<Configure>", lambda e: self.draw())
        self.bind("<Button-1>", self._click)

    def _click(self, e):
        x1, y1, x2, y2 = self._btn_box
        if x1 <= e.x <= x2 and y1 <= e.y <= y2:
            self.on_play()

    def draw(self):
        self.delete("all")
        w, h = self.winfo_width(), self.winfo_height()
        if w < 20:
            return
        n = max(2, int(w / 4))
        cols = gradient_colors(self.hue1, self.hue2, n)
        for i, col in enumerate(cols):
            self.create_rectangle(i * w / n, 0, (i + 1) * w / n + 1, h, outline="", fill=col)
        pad = 24
        self.create_text(pad + 1, pad + 1, text=self.title, anchor="nw", fill="#000000", font=(FONT, 20, "bold"))
        self.create_text(pad, pad, text=self.title, anchor="nw", fill="#ffffff", font=(FONT, 20, "bold"))
        self.create_text(pad + 1, pad + 37, text=self.subtitle, anchor="nw", fill="#000000", font=(FONT, 10))
        self.create_text(pad, pad + 36, text=self.subtitle, anchor="nw", fill="#f0f0f0", font=(FONT, 10))
        bw, bh = 150, 44
        x1, y1 = pad, h - pad - bh
        x2, y2 = x1 + bw, y1 + bh
        self._btn_box = (x1, y1, x2, y2)
        rrect(self, x1, y1, x2, y2, bh / 2, fill="#ffffff", outline="")
        self.create_text((x1 + x2) / 2, (y1 + y2) / 2, text=self.button_text, fill="#1a1a1a", font=(FONT, 13, "bold"))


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


# ───────────────────────── application ─────────────────────────

class App:
    PAGES = ["Play", "Instances", "Optimize", "Mods", "Packs", "Account", "Appearance", "Settings"]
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
        self.root.geometry("1360x780")
        self.root.minsize(1200, 680)
        self.q = queue.Queue()
        self.core = Core(log=lambda s: self.q.put(("log", s)),
                         progress=lambda f, t: self.q.put(("prog", (f, t))))
        self.page, self.busy, self.versions = "Play", False, []
        self.log_lines, self.prog, self.status_text = [], (0.0, ""), ""
        self.logbox = self.bar = self.status_lbl = self.acct_lbl = None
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

    def show(self, page):
        self.page = page
        if page != "Account":
            self.show_id = False
        if self._built_hue != (self.cfg["hue"], self.cfg["hue2"]):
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
        self._built_hue = (self.cfg["hue"], self.cfg["hue2"])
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

        outer = tk.Frame(self.root, bg=T["bg"])
        outer.pack(fill="both", expand=True, padx=12, pady=12)

        top = tk.Frame(outer, bg=T["panel"], highlightbackground=T["line"], highlightthickness=1, height=64)
        top.pack(side="top", fill="x")
        top.pack_propagate(False)

        left = tk.Frame(top, bg=T["panel"])
        left.pack(side="left", padx=(16, 4), pady=8)
        if self.logo:
            tk.Label(left, image=self.logo, bg=T["panel"]).pack(side="left", padx=(0, 8))
        titles = tk.Frame(left, bg=T["panel"])
        titles.pack(side="left")
        tk.Label(titles, text="J I N X E D", bg=T["panel"], fg=T["accent"], font=(FONT, 13, "bold")).pack(anchor="w")
        tk.Label(titles, text="LAUNCHER  v" + APP_VER, bg=T["panel"], fg=T["dim"], font=(FONT, 9)).pack(anchor="w")

        nav = tk.Frame(top, bg=T["panel"])
        nav.pack(side="left", padx=12)
        nav_labels = {"Appearance": "Theme"}   # the full page name is still used for dispatch/state; only the button text is shortened
        self.nav = {}
        for n in self.PAGES:
            self.nav[n] = Pill(nav, T, nav_labels.get(n, n), lambda n=n: self.show(n), bg=T["panel"],
                               active=(n == self.page), width=108, height=34)
            self.nav[n].pack(side="left", padx=3)

        acct = tk.Frame(top, bg=T["panel"], cursor="hand2")
        acct.pack(side="right", padx=16)
        acct_name = self.cfg["account"].get("name", "Player")
        who = tk.Frame(acct, bg=T["panel"])
        tk.Label(who, text=acct_name, bg=T["panel"], fg=T["text"], font=(FONT, 10, "bold")).pack(anchor="w")
        tk.Label(who, text="Manage account", bg=T["panel"], fg=T["accent"], font=(FONT, 9)).pack(anchor="w")
        avatar = Avatar(acct, T, (acct_name[:1] or "P").upper())
        avatar.pack(side="left", padx=(0, 8))
        who.pack(side="left")
        for w in (acct, avatar, who, *who.winfo_children()):
            w.bind("<Button-1>", lambda e: self.show("Account"))

        GradientBar(outer, T, self.cfg["hue"], self.cfg["hue2"], height=4).pack(fill="x")

        self.holder = tk.Frame(outer, bg=T["bg"])
        self.holder.pack(side="top", fill="both", expand=True, pady=(10, 0))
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
        a = self.cfg["account"]
        name = a.get("name", "Player")
        ids = self.version_ids()
        cur = self.cfg["version"] if self.cfg["version"] in ids else (ids[0] if ids else self.cfg["version"])
        self.cfg["version"] = cur

        hero_sub = "%s  |  %s  |  %d MB" % (self.cfg["loader"].title(), self.cfg["profile"], self.cfg["ram"])
        HeroCard(p, T, self.cfg["hue"], self.cfg["hue2"], "Minecraft " + cur, hero_sub,
                 "WORKING..." if self.busy else "PLAY", self.play).pack(fill="x", pady=(0, 12))

        cards = tk.Frame(p, bg=T["bg"])
        cards.pack(fill="x", pady=(0, 10))

        def stat_card(master, title, value):
            c = tk.Frame(master, bg=T["card"], highlightbackground=T["line"], highlightthickness=1)
            tk.Label(c, text=title, bg=T["card"], fg=T["dim"], font=(FONT, 9)).pack(anchor="w", padx=12, pady=(10, 0))
            tk.Label(c, text=value, bg=T["card"], fg=T["accent"], font=(FONT, 13, "bold")).pack(anchor="w", padx=12, pady=(0, 10))
            return c

        stat_card(cards, "Instance", self.cfg["instance"]).pack(side="left", fill="both", expand=True, padx=(0, 6))
        stat_card(cards, "Account", "%s (%s)" % (name, "Microsoft" if a.get("type") == "ms" else "Offline")
                  ).pack(side="left", fill="both", expand=True, padx=6)
        stat_card(cards, "Snapshots", "On" if self.cfg["snapshots"] else "Off").pack(
            side="left", fill="both", expand=True, padx=(6, 0))

        settings = tk.Frame(p, bg=T["card"], highlightbackground=T["line"], highlightthickness=1)
        settings.pack(fill="x", pady=(0, 10))
        inner = tk.Frame(settings, bg=T["card"])
        inner.pack(fill="x", padx=14, pady=10)

        r = self.row(inner, "Instance")
        ivar = tk.StringVar(value=self.cfg["instance"])
        ib = ttk.Combobox(r, textvariable=ivar, values=instance_names(self.cfg), width=20, style="T.TCombobox",
                          state="disabled" if self.busy else "readonly")
        ib.pack(side="right")
        ib.bind("<<ComboboxSelected>>", lambda e: self.pick_instance(ivar.get()))
        r = self.row(inner, "Version")
        var = tk.StringVar(value=cur)
        cb = ttk.Combobox(r, textvariable=var, values=ids, state="readonly", width=20, style="T.TCombobox")
        cb.pack(side="right")
        cb.bind("<<ComboboxSelected>>", lambda e: self.set_cfg("version", var.get()))

        r = self.row(inner, "Loader")
        for lname, key in (("Fabric", "fabric"), ("Quilt", "quilt"), ("Vanilla", "vanilla")):
            Pill(r, T, lname, lambda k=key: (self.set_cfg("loader", k), self.show("Play")),
                 active=self.cfg["loader"] == key, width=100, height=30).pack(side="right", padx=(6, 0))

        r = self.row(inner, "Show snapshots")
        Switch(r, T, self.cfg["snapshots"], lambda v: (self.set_cfg("snapshots", v), self.show("Play"))).pack(side="right")

        self.bar = Bar(p, T)
        self.bar.pack(fill="x")
        self.status_lbl = tk.Label(p, text=self.prog[1], bg=T["bg"], fg=T["dim"], font=(FONT, 9), anchor="w")
        self.status_lbl.pack(fill="x", pady=(2, 6))
        self.bar.after(50, lambda: self.bar.set(self.prog[0]))
        bt = tk.Frame(p, bg=T["bg"])
        bt.pack(fill="x", pady=(0, 6))
        for text, cmd in (("Copy log", self.copy_log), ("Open logs folder", lambda: self.open_path(GAME / "logs"))):
            Pill(bt, T, text, cmd, height=30).pack(side="left", fill="x", expand=True, padx=3)
        hide = self.cfg.get("hide_logs", False)
        hd = tk.Label(p, text="> Logs (click to show)" if hide else "v Logs (click to collapse)", bg=T["bg"],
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
            box.insert("end", "%s %s    %s, %s" % ("*" if n == active else " ", n, d.get("version", "?"),
                                                  str(d.get("loader", "?")).title()))
        box.selection_set(names.index(active))

        def chosen():
            sel = box.curselection()
            return names[sel[0]] if sel else None

        bt = tk.Frame(p, bg=T["bg"])
        bt.pack(fill="x", pady=(10, 4))
        for text, cmd, fill in (("Use selected", lambda: chosen() and self.pick_instance(chosen()), True),
                                ("Delete", lambda: self.delete_instance(chosen()), False),
                                ("Open folder", lambda: chosen() and self.open_path(instance_dir(chosen())), False)):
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

    def create_instance(self, name):
        name = name.strip()
        if self.busy:
            self.core.log("Wait for the current task to finish first")
            return
        err = instance_name_error(name, self.cfg)
        if err:
            self.core.log(err)
            return
        self.cfg["instances"][name] = {"version": self.cfg["version"], "loader": self.cfg["loader"], "installed": {},
                                       "installed_packs": {}, "ram": self.cfg["ram"], "jvm_args": "", "profile": self.cfg["profile"]}
        instance_dir(name).mkdir(parents=True, exist_ok=True)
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
        if not messagebox.askyesno("Delete instance", "Delete '%s' and everything in it (worlds, mods, settings)?\n\n"
                                                      "This cannot be undone." % name):
            return
        msg = "Deleted instance " + name
        try:
            d = instance_dir(name)
            if d.exists() and d.resolve().parent == INSTANCES.resolve():
                shutil.rmtree(d)
            self.cfg["instances"].pop(name, None)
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
        for text, cmd in (("Add mod files...", self.add_files), ("Enable / disable", toggle),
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
            self.core.log("Searching Modrinth...")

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
        for text, cmd in (("Add pack files...", self.add_pack_files), ("Remove selected", remove),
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
                self.core.log("Adding %s..." % slug)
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
                self.core.log("Adding %s for %s..." % (slug, mc))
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
                self.core.log("Looking up Fabric API for %s..." % mc)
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

    def page_appearance(self, p):
        T = self.T
        self.header(p, "Appearance", "dark mode, pick your accent")
        tk.Label(p, text="Click or drag a bar to set that colour. The gradient below blends the two.",
                 bg=T["bg"], fg=T["dim"], font=(FONT, 9)).pack(anchor="w", pady=(0, 8))

        lbl1 = tk.Label(p, text="Colour 1: hue %d" % self.cfg["hue"], bg=T["bg"], fg=T["accent"], font=(FONT, 11))
        lbl2 = tk.Label(p, text="Colour 2: hue %d" % self.cfg["hue2"], bg=T["bg"],
                        fg=palette(self.cfg["hue2"])["accent"], font=(FONT, 11))
        prev = Pill(p, T, "Preview", lambda: None, filled=True, height=40)
        grad = None   # GradientBar is created further down; drag callbacks just read this name at call time

        def refresh_grad(h1, h2):
            if grad is not None:
                grad.set_hues(h1, h2)

        def drag1(h):
            prev.T = palette(h)
            prev.draw()
            lbl1.configure(text="Colour 1: hue %d" % h, fg=palette(h)["accent"])
            refresh_grad(h, self.cfg["hue2"])

        def commit1(h):
            self.set_cfg("hue", h)
            self.show("Appearance")

        def drag2(h):
            lbl2.configure(text="Colour 2: hue %d" % h, fg=palette(h)["accent"])
            refresh_grad(self.cfg["hue"], h)

        def commit2(h):
            self.set_cfg("hue2", h)
            self.show("Appearance")

        tk.Label(p, text="Colour 1 (main accent)", bg=T["bg"], fg=T["dim"], font=(FONT, 9)).pack(anchor="w")
        HueBar(p, T, self.cfg["hue"], drag1, commit1).pack(fill="x")
        lbl1.pack(anchor="w", pady=(4, 10))

        tk.Label(p, text="Colour 2 (gradient end)", bg=T["bg"], fg=T["dim"], font=(FONT, 9)).pack(anchor="w")
        HueBar(p, T, self.cfg["hue2"], drag2, commit2).pack(fill="x")
        lbl2.pack(anchor="w", pady=(4, 10))

        tk.Label(p, text="Gradient preview", bg=T["bg"], fg=T["dim"], font=(FONT, 9)).pack(anchor="w")
        grad = GradientBar(p, T, self.cfg["hue"], self.cfg["hue2"])
        grad.pack(fill="x", pady=(4, 10))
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
            tk.Label(r, text=("x " if done else "  ") + name, bg=T["bg"], fg=T["accent"] if done else T["text"],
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
                self.core.log("Installing %d mods for %s..." % (len(sel), mc))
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

        if not IS_WIN:   # both only exist on Linux
            r = self.row(p, "Use GameMode (if installed)")
            Switch(r, T, self.cfg["gamemode"], lambda v: self.set_cfg("gamemode", v)).pack(side="right")
            r = self.row(p, "Use dedicated GPU (hybrid laptops)")
            Switch(r, T, self.cfg["gpu"], lambda v: self.set_cfg("gpu", v)).pack(side="right")

        tk.Label(p, text="\nGame folder: %s\nShared files: %s" % (GAME, MC), bg=T["bg"], fg=T["dim"],
                 font=(FONT, 9), justify="left").pack(anchor="w")
        Pill(p, T, "Open game folder", lambda: self.open_path(GAME), height=34).pack(fill="x", pady=(12, 4))
        Pill(p, T, "Add to Start menu (with icon)" if IS_WIN else "Add to app menu (with icon)", self.add_shortcut, height=34).pack(fill="x", pady=4)
        self.status_lbl = tk.Label(p, text="", bg=T["bg"], fg=T["dim"], font=(FONT, 9), anchor="w")
        self.status_lbl.pack(fill="x")

    def add_shortcut(self):
        try:
            self.core.log("Shortcut created: %s" % install_shortcut())
        except Exception as e:
            self.core.log("Could not create menu entry: %s" % e)

    def open_path(self, path):
        Path(path).mkdir(parents=True, exist_ok=True)
        if IS_WIN:
            os.startfile(str(path))
        else:
            subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", str(path)],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    # ── play flow
    def play(self):
        if self.busy:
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
            log("Starting game as %s..." % auth[0])
            game, started = GAME, time.time()
            proc = subprocess.Popen(cmd, cwd=str(game), env=launch_env(self.cfg), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                    text=True, encoding="utf-8", errors="replace", **NOWIN)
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
    if sys.stderr is None:   # started without a console (pythonw / Start Menu): keep error messages in a file
        ROOT.mkdir(parents=True, exist_ok=True)
        sys.stderr = open(ROOT / "launcher-errors.log", "a", encoding="utf-8", buffering=1)
    if "--install" in sys.argv:
        print("Shortcut created:", install_shortcut())
        return
    App().root.mainloop()


if __name__ == "__main__":
    main()
