# -*- coding: utf-8 -*-
"""Runtime configuration for PPT Video Speech.

Everything is resolved relative to this repository or from environment
variables. No machine-specific paths and no external project are required.
"""
import os
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APP_DIR = ROOT / "app"
WEB_DIR = APP_DIR / "web"
TASKS_DIR = APP_DIR / "tasks"
STORAGE = ROOT / "storage"
UPLOADS = STORAGE / "uploads"
INDEX = WEB_DIR / "index.html"
SCENE_ENGINE = APP_DIR / "scene_engine.py"
PYTHON = Path(sys.executable)

for _directory in (TASKS_DIR, STORAGE, UPLOADS):
    _directory.mkdir(parents=True, exist_ok=True)


def load_dotenv(path=None):
    """Load KEY=VALUE lines from a .env file without overriding real env vars."""
    path = Path(path) if path else ROOT / ".env"
    if not path.is_file():
        return
    for raw in path.read_text(encoding="utf-8-sig").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key:
            os.environ.setdefault(key, value)


load_dotenv()


def env_int(name, default):
    try:
        return int(os.environ.get(name, "") or default)
    except (TypeError, ValueError):
        return default


HOST = os.environ.get("PPTVS_HOST", "127.0.0.1")
# The original/enhanced app keeps 8767. This standalone repo defaults to 8768
# so both can run side by side without fighting over the same port.
PORT = env_int("PPTVS_PORT", 8768)
EDITION = "github-standalone"
VOICE = os.environ.get("PPTVS_VOICE", "zh-CN-XiaoxiaoNeural")


def _default_subtitle_font():
    """Pick a common CJK font per OS; always overridable by PPTVS_SUBTITLE_FONT."""
    if sys.platform == "win32":
        return "Microsoft YaHei"
    if sys.platform == "darwin":
        return "PingFang SC"
    return "Noto Sans CJK SC"


SUBTITLE_FONT = os.environ.get("PPTVS_SUBTITLE_FONT", "").strip() or _default_subtitle_font()


def get_key():
    """Return the Zhipu API key from env/.env, with a Windows registry fallback."""
    key = os.environ.get("ZHIPU_API_KEY", "").strip()
    if key:
        return key
    if sys.platform == "win32":
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as handle:
                return winreg.QueryValueEx(handle, "ZHIPU_API_KEY")[0].strip()
        except Exception:
            pass
    return ""


def ffmpeg_path():
    """Resolve an ffmpeg executable from explicit config, repo tools, or PATH."""
    explicit = (os.environ.get("PPTVS_FFMPEG") or os.environ.get("FFMPEG_BIN") or "").strip()
    names = ("ffmpeg.exe", "ffmpeg") if sys.platform == "win32" else ("ffmpeg", "ffmpeg.exe")
    candidates = []
    if explicit:
        p = Path(explicit).expanduser()
        candidates.append(p / names[0] if p.is_dir() else p)
    for name in names:
        candidates.append(ROOT / ".local-tools" / "ffmpeg" / "bin" / name)
        candidates.append(ROOT / "tools" / "ffmpeg" / "bin" / name)
        candidates.append(ROOT / name)
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    found = shutil.which("ffmpeg")
    if found:
        return Path(found)
    return ROOT / ".local-tools" / "ffmpeg" / "bin" / names[0]


def ffmpeg_available():
    path = ffmpeg_path()
    return path.is_file() or bool(shutil.which("ffmpeg"))
