import os
import jwt

from datetime import datetime, timedelta, timezone
from pathlib import Path
from dotenv import load_dotenv


from database import LOCAL

if LOCAL:
    import secrets
    SECRET_KEY = secrets.token_hex(32)
else:
    load_dotenv(Path(__file__).with_name(".env"))
    SECRET_KEY = os.environ["JWT_SECRET"]

ALGORITHM = "HS256"

TOKEN_EXPIRE_MINUTES = 30


# Generate access token

def create_access_token(user_id):

    now = datetime.now(timezone.utc)

    expiration = now + timedelta(
        minutes=TOKEN_EXPIRE_MINUTES
    )

    payload = {
        "sub": str(user_id),
        "iat": now,
        "exp": expiration,
        "iss": "career-assistant",
        "aud": "career-assistant-api"
    }

    token = jwt.encode(
        payload,
        SECRET_KEY,
        algorithm=ALGORITHM
    )

    return token


# Decode and validate token

def decode_access_token(token):

    payload = jwt.decode(

        token,

        SECRET_KEY,

        algorithms=[ALGORITHM],

        issuer="career-assistant",

        audience="career-assistant-api",

        options={
            "require": ["sub", "iat", "exp", "iss", "aud"]
        }

    )

    return payload