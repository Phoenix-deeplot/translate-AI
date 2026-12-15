from typing import Optional
from fastapi import APIRouter
from pydantic import BaseModel, Field

from ..database import get_db

router = APIRouter(prefix="/api/v1/profile", tags=["profile"])


class ProfileUpdate(BaseModel):
    cefr_level: Optional[str] = Field(None, pattern="^(A1|A2|B1|B2|C1|C2)$")
    vocab_size: Optional[int] = Field(None, ge=500, le=30000)
    annotation_density: Optional[float] = Field(None, ge=0.0, le=0.30)
    reading_mode: Optional[str] = Field(None, pattern="^(original|adaptive|intensive)$")
    active_llm_profile: Optional[str] = None
    auto_syntax: Optional[bool] = None


@router.get("")
def get_profile():
    with get_db() as conn:
        row = conn.execute("SELECT * FROM user_profile WHERE user_id = 'default'").fetchone()
        return dict(row)


@router.patch("")
def update_profile(payload: ProfileUpdate):
    updates = {k: v for k, v in payload.model_dump().items() if v is not None}
    if "auto_syntax" in updates:
        updates["auto_syntax"] = 1 if updates["auto_syntax"] else 0
    if "vocab_size" in updates or "cefr_level" in updates:
        # Reset adaptive offset whenever user explicitly sets vocabulary size or CEFR level
        updates["vocab_offset"] = 0
    if not updates:
        return get_profile()

    set_clause = ", ".join(f"{k} = ?" for k in updates.keys())
    values = list(updates.values())

    with get_db() as conn:
        conn.execute(
            f"UPDATE user_profile SET {set_clause}, updated_at = datetime('now') WHERE user_id = 'default'",
            values,
        )
        row = conn.execute("SELECT * FROM user_profile WHERE user_id = 'default'").fetchone()
        return dict(row)
