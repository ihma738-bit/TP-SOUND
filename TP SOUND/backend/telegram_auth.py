import hashlib, hmac, time
from urllib.parse import parse_qsl
from fastapi import Header, HTTPException
from .config import get_settings

def verify_init_data(init_data: str, max_age: int = 86400) -> dict[str, str]:
    if not init_data:
        raise HTTPException(401, "Telegram initData is required")
    pairs = dict(parse_qsl(init_data, keep_blank_values=True))
    received = pairs.pop("hash", "")
    auth_date = int(pairs.get("auth_date", "0"))
    if not received or time.time() - auth_date > max_age:
        raise HTTPException(401, "Expired Telegram initData")
    secret = hmac.new(b"WebAppData", get_settings().bot_token.encode(), hashlib.sha256).digest()
    check = "\n".join(f"{k}={pairs[k]}" for k in sorted(pairs))
    expected = hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, received):
        raise HTTPException(401, "Invalid Telegram initData signature")
    return pairs

async def telegram_user(x_telegram_init_data: str = Header(default="")) -> dict:
    data = verify_init_data(x_telegram_init_data)
    import json
    try: return json.loads(data["user"])
    except (KeyError, ValueError): raise HTTPException(401, "Telegram user is missing")

