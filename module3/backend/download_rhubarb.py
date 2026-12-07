"""
One-time script: download Rhubarb Lip Sync binary for Windows x64.

Run once from module3/backend/:
    python download_rhubarb.py

Downloads the v1.13.0 release ZIP from GitHub, extracts rhubarb.exe, and
places it next to this script.  Linux/macOS users: set RHUBARB_PATH to the
path of the rhubarb binary after downloading the appropriate release archive
from https://github.com/DanielSWolf/rhubarb-lip-sync/releases
"""
import io
import sys
import urllib.request
import zipfile
from pathlib import Path

TAG = "v1.13.0"
WINDOWS_ASSET = f"rhubarb-lip-sync-{TAG[1:]}-win64.zip"
DOWNLOAD_URL = (
    f"https://github.com/DanielSWolf/rhubarb-lip-sync/releases/download/"
    f"{TAG}/{WINDOWS_ASSET}"
)
DEST = Path(__file__).parent / "rhubarb.exe"


def main() -> None:
    if DEST.exists():
        print(f"rhubarb.exe already present at {DEST} — nothing to do.")
        return

    print(f"Downloading {DOWNLOAD_URL} ...")
    with urllib.request.urlopen(DOWNLOAD_URL) as resp:  # noqa: S310
        data = resp.read()

    with zipfile.ZipFile(io.BytesIO(data)) as zf:
        # Find rhubarb.exe anywhere inside the ZIP
        exe_names = [n for n in zf.namelist() if n.endswith("rhubarb.exe")]
        if not exe_names:
            print("ERROR: rhubarb.exe not found in ZIP archive.", file=sys.stderr)
            sys.exit(1)
        exe_name = exe_names[0]
        DEST.write_bytes(zf.read(exe_name))

    print(f"Extracted {exe_name} → {DEST}")
    print("Done. Restart module3 backend to pick up the binary.")


if __name__ == "__main__":
    main()
