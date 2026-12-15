import threading
import time
from collections import defaultdict
from fastapi import HTTPException, Request

from ..config import APP_MODE, TRIAL_MAX_CALLS, TRIAL_WINDOW_SECONDS

_LOCK = threading.Lock()
_USAGE: dict[str, list[float]] = defaultdict(list)


def _extract_keys(request: Request) -> list[str]:
    forwarded = request.headers.get("x-forwarded-for", "")
    ip = forwarded.split(",")[0].strip() if forwarded else (request.client.host if request.client else "unknown")
    client_id = request.headers.get("x-trial-client-id", "").strip()
    keys = [f"ip:{ip}"]
    if client_id:
        keys.append(f"cid:{client_id}")
    return keys


def _prune(timestamps: list[float], now: float) -> list[float]:
    cutoff = now - TRIAL_WINDOW_SECONDS
    return [t for t in timestamps if t > cutoff]


def get_trial_remaining(request: Request) -> int:
    if APP_MODE != "web_trial":
        return 9999
    now = time.time()
    keys = _extract_keys(request)
    with _LOCK:
        used = 0
        for k in keys:
            _USAGE[k] = _prune(_USAGE[k], now)
            used = max(used, len(_USAGE[k]))
    return max(0, TRIAL_MAX_CALLS - used)


def consume_trial_quota(request: Request) -> int:
    """Check and consume 1 trial AI call in web_trial mode. Raises 429 if exhausted."""
    if APP_MODE != "web_trial":
        return 9999
    now = time.time()
    keys = _extract_keys(request)
    with _LOCK:
        used = 0
        for k in keys:
            _USAGE[k] = _prune(_USAGE[k], now)
            used = max(used, len(_USAGE[k]))

        if used >= TRIAL_MAX_CALLS:
            raise HTTPException(
                status_code=429,
                detail="免费试用额度已用完（每 6 小时限 3 次 AI 解析）。下载桌面版即可无限畅读并接入本地模型！",
            )

        for k in keys:
            _USAGE[k].append(now)
        return max(0, TRIAL_MAX_CALLS - (used + 1))
