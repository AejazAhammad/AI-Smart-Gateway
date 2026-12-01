import secrets
from app.config import settings

def verify_api_key(api_key):
    return secrets.compare_digest(
        api_key or "",
        settings.GATEWAY_API_KEY
    )