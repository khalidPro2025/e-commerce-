import hmac
from fastapi import Header, HTTPException
from .config import settings

async def require_api_key(x_api_key: str | None = Header(default=None)):
    if not x_api_key or not hmac.compare_digest(x_api_key, settings.api_key):
        raise HTTPException(401, "Clé API invalide")
