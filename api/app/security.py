import base64
import hashlib
import hmac
from fastapi import Header, HTTPException
from .config import settings

def verify_wc_signature(body: bytes, signature: str | None) -> bool:
    if not signature or not settings.wc_webhook_secret: return False
    expected = base64.b64encode(hmac.new(settings.wc_webhook_secret.encode(), body, hashlib.sha256).digest()).decode()
    return hmac.compare_digest(signature, expected)

async def require_api_key(x_api_key: str | None = Header(default=None)):
    if not x_api_key or not hmac.compare_digest(x_api_key, settings.api_key):
        raise HTTPException(401, "Clé API invalide")
