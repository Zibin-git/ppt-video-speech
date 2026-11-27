# -*- coding: utf-8 -*-
"""Print detected platform/runtime info (no network, no API key needed)."""
import platform
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app import config  # noqa: E402


def main():
    print("OS          :", platform.system(), platform.release())
    print("Machine     :", platform.machine())
    print("Python      :", platform.python_version(), "(%s)" % sys.executable)
    print("FFmpeg path :", config.ffmpeg_path())
    if config.ffmpeg_available():
        try:
            out = subprocess.run(
                [str(config.ffmpeg_path()), "-version"],
                capture_output=True, text=True, errors="replace", timeout=10,
            ).stdout.splitlines()
            print("FFmpeg ver  :", out[0] if out else "unknown")
        except Exception as exc:
            print("FFmpeg ver  : could not run (%s)" % exc)
    else:
        print("FFmpeg ver  : NOT FOUND — install FFmpeg or set PPTVS_FFMPEG")
    print("Subtitle font:", config.SUBTITLE_FONT, "(override with PPTVS_SUBTITLE_FONT)")
    print("LLM provider :", __import__("app.llm", fromlist=["get_llm_provider"]).get_llm_provider().name)
    print("Repo root   :", ROOT)


if __name__ == "__main__":
    main()
