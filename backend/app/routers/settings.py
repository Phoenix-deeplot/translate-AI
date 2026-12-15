from pathlib import Path
from typing import Literal, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from ..config import APP_MODE
from ..services.llm import list_llm_profiles, save_profile_override, test_llm_connection

router = APIRouter(prefix="/api/v1/settings", tags=["settings"])


class LLMProfileUpdate(BaseModel):
    key: str
    label: str
    provider_type: Literal["openai_compat", "local_gguf"] = "openai_compat"
    base_url: str = ""
    model: str = ""
    model_path: str = ""
    api_key: Optional[str] = None


class LLMTestRequest(BaseModel):
    key: str


class ScanPathRequest(BaseModel):
    path: str


@router.get("/llm")
def get_llm_settings():
    if APP_MODE == "web_trial":
        return []
    return list_llm_profiles(include_urls=True)


@router.put("/llm")
def upsert_llm_setting(payload: LLMProfileUpdate):
    if APP_MODE == "web_trial":
        raise HTTPException(status_code=403, detail="Web 试用版不开放自定义模型与 Key 设置，请下载桌面端使用")
    data: dict = {
        "label": payload.label.strip(),
        "provider_type": payload.provider_type,
        "base_url": payload.base_url.strip(),
        "model": payload.model.strip() or (Path(payload.model_path).stem if payload.model_path else ""),
        "model_path": payload.model_path.strip(),
    }
    if payload.api_key is not None and payload.api_key.strip():
        data["api_key"] = payload.api_key.strip()
    save_profile_override(payload.key.strip(), data)
    return list_llm_profiles(include_urls=True)


@router.post("/llm/test")
def test_llm(payload: LLMTestRequest):
    try:
        return test_llm_connection(payload.key)
    except Exception as exc:
        return {"ok": False, "message": str(exc)}


@router.post("/llm/scan-path")
def scan_local_model_path(payload: ScanPathRequest):
    p = Path(payload.path.strip())
    if not p.exists():
        return {"exists": False, "files": [], "message": "路径不存在"}
    if p.is_file():
        return {"exists": True, "files": [str(p)], "message": f"已定位模型文件: {p.name}"}
    ggufs = sorted(str(f) for f in p.glob("*.gguf"))
    return {
        "exists": True,
        "files": ggufs,
        "message": f"在文件夹中找到 {len(ggufs)} 个 .gguf 模型文件" if ggufs else "该文件夹下未找到 .gguf 文件",
    }
