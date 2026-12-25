"""Build the reproducible, manifest-first MicroPythonOS package."""

import json
from pathlib import Path
from zipfile import ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parent
APP = ROOT / "app"
FILES = (
    "MANIFEST.JSON",
    "assets/piggy_rally.py",
    "assets/rally_course.py",
    "assets/rally_scale.py",
    "assets/rally_audio.py",
    "res/rally.dat",
    "res/desert.dat",
    "res/moon.dat",
    "res/christmas.dat",
    "res/rally_music.wav",
    "res/rally_rev.wav",
    "res/rally_land.wav",
    "res/rally_pickup.wav",
    "res/rally_crash.wav",
    "assets/piggy_rally_presents.py",
    "res/lightningpiggy-logo.png",
    "icon_64x64.png",
)


def build():
    prefix = json.loads((APP / FILES[0]).read_text())["fullname"] + "/"
    with ZipFile(ROOT / "Piggy-Rally.mpk", "w") as archive:
        directory = ZipInfo(prefix)
        directory.external_attr = (0o40755 << 16) | 0x10
        archive.writestr(directory, b"")
        for filename in FILES:
            archive.writestr(ZipInfo(prefix + filename), (APP / filename).read_bytes())


if __name__ == "__main__":
    build()
