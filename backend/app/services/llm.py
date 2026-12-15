import hashlib
import json
import re
import threading
from pathlib import Path
from typing import Any, Optional

from openai import OpenAI

from ..config import APP_MODE, CONFIG, DATA_DIR
from ..database import get_db

LLM_OVERRIDE_PATH = DATA_DIR / "llm_settings.json"
_GGUF_CACHE: dict[str, Any] = {}
_GGUF_LOCK = threading.Lock()


def _resolve_gguf_path(path_str: str) -> Path:
    # Clean accidental spaces around slashes, e.g. "E:\\models /file.gguf"
    cleaned = re.sub(r"\s*([/\\])\s*", r"\1", path_str.strip())
    p = Path(cleaned)
    if p.is_dir():
        ggufs = sorted(p.glob("*.gguf"))
        if not ggufs:
            raise FileNotFoundError(f"文件夹中未找到 .gguf 模型文件: {p}")
        return ggufs[0]
    if not p.exists():
        raise FileNotFoundError(f"本地模型文件不存在: {p}")
    return p


def _run_local_gguf(model_path: str, system_prompt: str, user_prompt: str, max_tokens: int = 1024) -> str:
    try:
        from llama_cpp import Llama
    except ImportError:
        raise RuntimeError(
            "直接加载 .gguf 文件需要安装 llama-cpp-python（请在后端虚拟环境执行 pip install llama-cpp-python），"
            "或者使用 Ollama（http://localhost:11434/v1）加载本地模型。"
        )
    resolved = _resolve_gguf_path(model_path)
    key = str(resolved)
    with _GGUF_LOCK:
        if key not in _GGUF_CACHE:
            _GGUF_CACHE[key] = Llama(model_path=key, n_ctx=4096, n_threads=6, verbose=False)
        llm = _GGUF_CACHE[key]
        res = llm.create_chat_completion(
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.2,
            max_tokens=max_tokens,
        )
    return (res["choices"][0]["message"]["content"] or "").strip()


def _load_merged_profiles() -> dict[str, dict[str, Any]]:
    base_profiles: dict[str, dict[str, Any]] = {
        k: dict(v) for k, v in CONFIG.get("llm", {}).get("profiles", {}).items()
    }
    if LLM_OVERRIDE_PATH.exists():
        try:
            overrides = json.loads(LLM_OVERRIDE_PATH.read_text(encoding="utf-8"))
            if isinstance(overrides, dict):
                for k, v in overrides.items():
                    if isinstance(v, dict):
                        base_profiles[k] = {**base_profiles.get(k, {}), **v}
        except Exception:
            pass
    return base_profiles


def save_profile_override(key: str, data: dict[str, Any]) -> None:
    LLM_OVERRIDE_PATH.parent.mkdir(parents=True, exist_ok=True)
    current: dict[str, Any] = {}
    if LLM_OVERRIDE_PATH.exists():
        try:
            current = json.loads(LLM_OVERRIDE_PATH.read_text(encoding="utf-8"))
        except Exception:
            current = {}
    existing = current.get(key, {})
    # Keep existing api_key if masked or omitted
    if not data.get("api_key") and existing.get("api_key"):
        data["api_key"] = existing["api_key"]
    current[key] = {**existing, **data}
    LLM_OVERRIDE_PATH.write_text(json.dumps(current, ensure_ascii=False, indent=2), encoding="utf-8")


def _get_active_profile_config() -> tuple[str, dict[str, Any]]:
    llm_cfg = CONFIG.get("llm", {})
    profiles = _load_merged_profiles()

    # In web_trial mode, automatically select the configured cloud API profile
    if APP_MODE == "web_trial":
        import os
        preferred = os.environ.get("TRIAL_LLM_PROFILE", "")
        if preferred and preferred in profiles:
            return preferred, profiles[preferred]
        for k, cfg in profiles.items():
            base_url = cfg.get("base_url", "")
            if "localhost" not in base_url and "127.0.0.1" not in base_url and cfg.get("api_key"):
                return k, cfg

    with get_db() as conn:
        row = conn.execute(
            "SELECT active_llm_profile FROM user_profile WHERE user_id = 'default'"
        ).fetchone()
        active_key = row["active_llm_profile"] if row else llm_cfg.get("active_profile", "local_qwen")

    profile = profiles.get(active_key) or next(iter(profiles.values()), {})
    return active_key, profile


def list_llm_profiles(include_urls: bool = False) -> list[dict[str, Any]]:
    profiles = _load_merged_profiles()
    active_key, _ = _get_active_profile_config()
    items = []
    for key, cfg in profiles.items():
        base_url = cfg.get("base_url", "")
        provider_type = cfg.get("provider_type", "local_gguf" if cfg.get("model_path") else "openai_compat")
        is_local = provider_type == "local_gguf" or "localhost" in base_url or "127.0.0.1" in base_url
        api_key = cfg.get("api_key", "")
        has_key = bool(api_key)
        entry: dict[str, Any] = {
            "key": key,
            "label": cfg.get("label", key),
            "model": cfg.get("model", ""),
            "provider_type": provider_type,
            "model_path": cfg.get("model_path", ""),
            "is_local": is_local,
            "configured": is_local or has_key,
            "active": key == active_key,
        }
        if include_urls:
            entry["base_url"] = base_url
            entry["has_api_key"] = has_key
            entry["masked_key"] = (
                f"{api_key[:4]}...{api_key[-4:]}" if len(api_key) >= 10 else ("已配置" if api_key else "")
            )
        items.append(entry)
    return items


def test_llm_connection(key: str) -> dict[str, Any]:
    profiles = _load_merged_profiles()
    cfg = profiles.get(key)
    if not cfg:
        raise ValueError(f"Profile '{key}' not found")

    provider_type = cfg.get("provider_type", "local_gguf" if cfg.get("model_path") else "openai_compat")
    if provider_type == "local_gguf":
        model_path = cfg.get("model_path", "")
        if not model_path:
            return {"ok": False, "message": "请先填写本地 .gguf 文件或模型文件夹路径"}
        reply = _run_local_gguf(model_path, "You are a helpful assistant.", "Reply with OK", max_tokens=16)
        return {"ok": True, "model": str(_resolve_gguf_path(model_path).name), "reply": reply}

    base_url = cfg.get("base_url", "")
    model = cfg.get("model", "")
    api_key = cfg.get("api_key", "") or "ollama"
    is_local = "localhost" in base_url or "127.0.0.1" in base_url
    if not is_local and not cfg.get("api_key"):
        return {"ok": False, "message": "未配置 API Key"}

    client = OpenAI(base_url=base_url, api_key=api_key, timeout=12)
    resp = client.chat.completions.create(
        model=model,
        max_tokens=16,
        messages=[{"role": "user", "content": "Reply with OK"}],
    )
    reply = (resp.choices[0].message.content or "").strip()
    return {"ok": True, "model": model, "reply": reply}


def _make_cache_key(task: str, text: str, model: str) -> str:
    norm = re.sub(r"\s+", " ", text.strip())
    raw = f"{task}::{model}::{norm}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _extract_json(raw: str) -> dict[str, Any]:
    raw = raw.strip()
    if raw.startswith("```"):
        raw = re.sub(r"^```(?:json)?\s*", "", raw)
        raw = re.sub(r"\s*```$", "", raw)
    return json.loads(raw)


def call_llm_json(
    task: str,
    system_prompt: str,
    user_prompt: str,
    cache_text: Optional[str] = None,
) -> dict[str, Any]:
    profile_key, profile_cfg = _get_active_profile_config()
    provider_type = profile_cfg.get("provider_type", "local_gguf" if profile_cfg.get("model_path") else "openai_compat")
    model = profile_cfg.get("model", "qwen2.5:7b")
    base_url = profile_cfg.get("base_url", "http://localhost:11434/v1")
    api_key = profile_cfg.get("api_key", "") or "ollama"
    timeout = CONFIG.get("llm", {}).get("timeout_seconds", 30)

    is_local = provider_type == "local_gguf" or "localhost" in base_url or "127.0.0.1" in base_url
    if not is_local and not profile_cfg.get("api_key"):
        raise RuntimeError(f"模型 [{profile_key}] 未配置 API Key，请在右上角「模型设置」中填写或切换至本地 Ollama。")

    cache_key = _make_cache_key(task, cache_text or user_prompt, model)
    with get_db() as conn:
        cached = conn.execute(
            "SELECT response_json FROM ai_cache WHERE cache_key = ?", (cache_key,)
        ).fetchone()
        if cached:
            data = json.loads(cached["response_json"])
            data["_cached"] = True
            data["_model"] = model
            return data

    if provider_type == "local_gguf":
        content = _run_local_gguf(profile_cfg.get("model_path", ""), system_prompt, user_prompt)
    else:
        client = OpenAI(base_url=base_url, api_key=api_key, timeout=timeout)
        resp = client.chat.completions.create(
            model=model,
            temperature=0.2,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        )
        content = resp.choices[0].message.content or "{}"
    parsed = _extract_json(content)

    with get_db() as conn:
        conn.execute(
            """
            INSERT OR REPLACE INTO ai_cache (cache_key, task, model, response_json)
            VALUES (?, ?, ?, ?)
            """,
            (cache_key, task, model, json.dumps(parsed, ensure_ascii=False)),
        )

    parsed["_cached"] = False
    parsed["_model"] = model
    return parsed
