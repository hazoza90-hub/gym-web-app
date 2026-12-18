import os
import time
import json
import hmac
import hashlib
import base64
import bcrypt
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session
from database import get_db
from models import User, UserRole

# Keys derived deterministically for local dev or loaded from env (NFR-1.8)
_SECRET = os.environ.get("GYM_SECRET_KEY", "BenhaFit_SAD301_GymManager_SecretKey_2026!").encode("utf-8")
_AES_KEY = hashlib.sha256(_SECRET).digest()  # 32 bytes = AES-256

security_scheme = HTTPBearer(auto_error=False)


def hash_password(plain: str) -> str:
    return bcrypt.hashpw(plain.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(plain: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(plain.encode("utf-8"), hashed.encode("utf-8"))
    except Exception:
        return False


def encrypt_aes256(plaintext: str | None) -> str | None:
    """NFR-1.8: Encrypt sensitive PII / payment tokens using AES-256-GCM."""
    if not plaintext:
        return None
    aesgcm = AESGCM(_AES_KEY)
    nonce = os.urandom(12)
    ct = aesgcm.encrypt(nonce, plaintext.encode("utf-8"), None)
    return base64.urlsafe_b64encode(nonce + ct).decode("ascii")


def decrypt_aes256(token: str | None) -> str | None:
    if not token:
        return None
    try:
        raw = base64.urlsafe_b64decode(token.encode("ascii"))
        nonce, ct = raw[:12], raw[12:]
        return AESGCM(_AES_KEY).decrypt(nonce, ct, None).decode("utf-8")
    except Exception:
        return None


def mask_national_id(nid: str | None) -> str:
    if not nid:
        return "—"
    return ("*" * max(0, len(nid) - 4)) + nid[-4:]


def create_access_token(user: User, expires_sec: int = 86400) -> str:
    payload = {
        "sub": user.user_id,
        "role": user.role.value,
        "email": user.email,
        "exp": int(time.time()) + expires_sec,
    }
    p_b64 = base64.urlsafe_b64encode(json.dumps(payload).encode("utf-8")).decode("ascii")
    sig = hmac.new(_SECRET, p_b64.encode("ascii"), hashlib.sha256).hexdigest()
    return f"{p_b64}.{sig}"


def decode_access_token(token: str) -> dict:
    try:
        p_b64, sig = token.split(".", 1)
        expected = hmac.new(_SECRET, p_b64.encode("ascii"), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(sig, expected):
            raise ValueError("Invalid signature")
        payload = json.loads(base64.urlsafe_b64decode(p_b64.encode("ascii")).decode("utf-8"))
        if payload.get("exp", 0) < time.time():
            raise ValueError("Token expired")
        return payload
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired authentication token",
        )


def get_current_user(
    creds: HTTPAuthorizationCredentials = Depends(security_scheme),
    db: Session = Depends(get_db),
) -> User:
    if not creds:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication credentials required",
        )
    payload = decode_access_token(creds.credentials)
    user = db.query(User).filter(User.user_id == payload["sub"]).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found")
    return user


def require_roles(*allowed_roles: UserRole):
    """NFR-1.9: Role-Based Access Control (RBAC) isolation dependency."""
    def _checker(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"RBAC Denied: Role '{current_user.role.value}' is not authorized for this operation.",
            )
        return current_user
    return _checker
