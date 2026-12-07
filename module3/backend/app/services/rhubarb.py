"""
Rhubarb Lip Sync integration.

Calls the Rhubarb standalone binary to produce a mouth-cue timeline from a WAV
file on disk.  Returns None (instead of raising) when the binary is absent, the
process fails, or the output cannot be parsed -- the caller falls back to the
amplitude-based jaw-drop in that case.

Binary resolution (first found wins):
  1. RHUBARB_PATH environment variable
  2. <module3-root>/rhubarb.exe  (Windows)
  3. <module3-root>/rhubarb      (Linux / macOS)
"""
from __future__ import annotations

import json
import logging
import os
import subprocess
from pathlib import Path

logger = logging.getLogger(__name__)

_MODULE_ROOT = Path(__file__).resolve().parents[3]  # …/module3/backend


def _find_binary() -> Path | None:
    env_path = os.environ.get("RHUBARB_PATH")
    if env_path:
        p = Path(env_path)
        if p.is_file():
            return p
        logger.warning("RHUBARB_PATH set to %s but file not found", env_path)
        return None

    for name in ("rhubarb.exe", "rhubarb"):
        candidate = _MODULE_ROOT / name
        if candidate.is_file():
            return candidate

    return None


def run_rhubarb(wav_path: Path) -> list[dict] | None:
    """Return a list of mouth-cue dicts or None on any failure.

    Each dict has the shape: ``{"start": float, "end": float, "value": str}``
    where ``value`` is one of Rhubarb's 8 shapes A-H plus X (silence).
    """
    binary = _find_binary()
    if binary is None:
        logger.info(
            "Rhubarb binary not found — lip-sync cues unavailable. "
            "Place rhubarb.exe in %s or set RHUBARB_PATH.",
            _MODULE_ROOT,
        )
        return None

    try:
        proc = subprocess.run(
            [str(binary), "-f", "json", "-q", str(wav_path)],
            capture_output=True,
            timeout=30,
        )
    except subprocess.TimeoutExpired:
        logger.warning("Rhubarb timed out on %s", wav_path)
        return None
    except Exception:
        logger.exception("Failed to launch Rhubarb binary")
        return None

    if proc.returncode != 0:
        logger.warning(
            "Rhubarb exited %d: %s", proc.returncode, proc.stderr.decode(errors="replace")
        )
        return None

    try:
        data = json.loads(proc.stdout)
        cues: list[dict] = data.get("mouthCues", [])
        return cues
    except (json.JSONDecodeError, AttributeError):
        logger.warning("Could not parse Rhubarb JSON output")
        return None
