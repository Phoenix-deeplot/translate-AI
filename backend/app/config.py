import os
import sys
from pathlib import Path
from typing import Any
import yaml

# When frozen with PyInstaller, bundled read-only assets live in sys._MEIPASS
ROOT_DIR = Path(__file__).resolve().parents[2]
BUNDLE_DIR = Path(getattr(sys, "_MEIPASS", str(ROOT_DIR)))
DATA_DIR = Path(os.environ.get("ZHISHU_DATA_DIR", str(ROOT_DIR / "data")))
CONFIG_PATH = BUNDLE_DIR / "config.yaml"


def _expand_env(value: Any) -> Any:
    if isinstance(value, str) and value.startswith("${") and value.endswith("}"):
        env_key = value[2:-1]
        return os.environ.get(env_key, "")
    if isinstance(value, dict):
        return {k: _expand_env(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_expand_env(v) for v in value]
    return value


def load_config() -> dict[str, Any]:
    if not CONFIG_PATH.exists():
        return {}
    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        raw = yaml.safe_load(f) or {}
    return _expand_env(raw)


CONFIG = load_config()
DB_PATH = DATA_DIR / "reading_engine.db"
APP_MODE = os.environ.get("APP_MODE", CONFIG.get("app", {}).get("mode", "desktop"))  # desktop | web_trial
DESKTOP_DOWNLOAD_URL = os.environ.get(
    "DESKTOP_DOWNLOAD_URL",
    CONFIG.get("app", {}).get("desktop_download_url", "https://github.com/zhishu-reading/releases"),
)
R2_PUBLIC_BASE_URL = os.environ.get("R2_PUBLIC_BASE_URL", "").rstrip("/")
CN_MIRROR_URL = os.environ.get("CN_MIRROR_URL", "")
TRIAL_MAX_CALLS = int(os.environ.get("TRIAL_MAX_CALLS", "3"))
TRIAL_WINDOW_SECONDS = int(os.environ.get("TRIAL_WINDOW_HOURS", "6")) * 3600
