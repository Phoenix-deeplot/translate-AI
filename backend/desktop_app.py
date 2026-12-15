import os
import shutil
import socket
import sys
import threading
import time
import urllib.request
from pathlib import Path

# 1. Configure desktop mode & writable user data directory BEFORE importing app
os.environ.setdefault("APP_MODE", "desktop")

bundle_dir = Path(getattr(sys, "_MEIPASS", str(Path(__file__).resolve().parents[1])))
user_data_dir = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "ZhishuReading" / "data"
user_data_dir.mkdir(parents=True, exist_ok=True)
os.environ["ZHISHU_DATA_DIR"] = str(user_data_dir)

# Seed prebuilt 59k-word SQLite DB on first launch
target_db = user_data_dir / "reading_engine.db"
bundled_db = bundle_dir / "data" / "reading_engine.db"
if not target_db.exists() and bundled_db.exists():
    shutil.copy2(bundled_db, target_db)

import uvicorn
import webview
from app.main import app


def _find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _start_server(port: int) -> None:
    uvicorn.run(app, host="127.0.0.1", port=port, log_level="warning")


def _wait_ready(port: int, timeout: float = 15.0) -> None:
    deadline = time.time() + timeout
    url = f"http://127.0.0.1:{port}/api/v1/health"
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=1.0) as resp:
                if resp.status == 200:
                    return
        except Exception:
            time.sleep(0.15)


def main() -> None:
    port = _find_free_port()
    t = threading.Thread(target=_start_server, args=(port,), daemon=True)
    t.start()
    _wait_ready(port)

    webview.create_window(
        title="知树翻译 — 个性化英文阅读与学习引擎",
        url=f"http://127.0.0.1:{port}",
        width=1280,
        height=820,
        min_size=(420, 640),
    )
    webview.start()


if __name__ == "__main__":
    main()
