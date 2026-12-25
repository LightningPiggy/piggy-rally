"""Extract and test the release in isolated MicroPythonOS desktop instances."""

from pathlib import Path
from zipfile import ZipFile
from PIL import Image
import os
import shutil
import subprocess
import sys
import time
import tempfile

ROOT = Path(__file__).resolve().parents[1]
OS = Path(sys.argv[1]).resolve()
BIN = OS / "lvgl_micropython/build/lvgl_micropy_unix"
SCREEN = ROOT / "screenshots"
SCREEN.mkdir(exist_ok=True)
TMP = ROOT / "tmp"
TMP.mkdir(exist_ok=True)


def check(w, h):
    with tempfile.TemporaryDirectory(dir=TMP) as temp:
        dest = Path(temp)
        for folder in ("lib", "builtin"):
            shutil.copytree(
                OS / "internal_filesystem" / folder, dest / folder, symlinks=True
            )
        for folder in ("data", "prefs", "apps"):
            (dest / folder).mkdir()
        board = dest / "lib/mpos/board/linux.py"
        board.write_text(
            board.read_text()
            .replace("TFT_HOR_RES=320", f"TFT_HOR_RES={w}", 1)
            .replace("TFT_VER_RES=240", f"TFT_VER_RES={h}", 1)
        )
        with ZipFile(ROOT / "Piggy-Rally.mpk") as package:
            package.extractall(dest / "apps")
        for extra in ([], ["reopen"], ["courses"], ["remember"]):
            cmd = [BIN, "-X", "heapsize=8M", ROOT / "tests/emulator.py"] + extra
            process = subprocess.Popen(
                cmd,
                cwd=dest,
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                env=dict(
                    os.environ,
                    TMPDIR=temp,
                    SDL_VIDEODRIVER="dummy",
                    SDL_AUDIODRIVER="dummy",
                    ALSA_CONFIG_PATH="/dev/null",
                ),
            )
            flag = dest / "finished"
            timeout = time.monotonic() + 40
            while (
                process.poll() is None
                and not flag.exists()
                and time.monotonic() < timeout
            ):
                time.sleep(0.03)
            process.terminate()
            output, _ = process.communicate(timeout=5)
            # Known desktop boot diagnostics for missing board peripherals.
            known = (
                "no ADC",
                "imu.drivers.iio:Error listing dir",
                "handling /builtin/apps got exception: [Errno 2] ENOENT",
            )
            unexpected = [
                line
                for line in output.splitlines()
                if ":ERROR:" in line and not any(message in line for message in known)
            ]
            if (
                unexpected
                or not flag.exists()
                or f"PASS {w} {h}" not in output
                or "Traceback" in output
            ):
                raise RuntimeError((process.returncode, output))
            flag.unlink()
            print(
                "\n".join(
                    line for line in output.splitlines() if ":ERROR:" not in line
                ),
                flush=True,
            )
        for f in dest.glob("*.raw"):
            im = Image.frombytes("RGB", (w, h), f.read_bytes(), "raw", "BGR;16")
            im.save(SCREEN / f"{w}x{h}-{f.stem}.png")


for dims in ((320, 240), (240, 320), (800, 480), (720, 720), (320, 170)):
    check(*dims)
