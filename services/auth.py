import json
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any

from app.config import settings


@dataclass
class OAuthTokenState:
    access_token: str | None = None
    token_type: str = "Bearer"
    expires_at: float | None = None
    last_error: str | None = None

    @property
    def is_valid(self) -> bool:
        if not self.access_token:
            return False
        if self.expires_at is None:
            return True
        return time.time() < self.expires_at - 30


class GrowwOAuthManager:
    def __init__(self) -> None:
        self._state = OAuthTokenState()

    def status(self) -> dict[str, Any]:
        return {
            "has_access_token": bool(self._state.access_token),
            "is_valid": self._state.is_valid,
            "token_type": self._state.token_type,
            "expires_at": self._state.expires_at,
            "last_error": self._state.last_error,
            "login_url_configured": bool(settings.groww_oauth_login_url),
        }

    def get_auth_headers(self) -> dict[str, str]:
        if not self._state.is_valid:
            return {}
        return {"Authorization": f"{self._state.token_type} {self._state.access_token}"}

    def set_token(
        self,
        *,
        access_token: str,
        token_type: str = "Bearer",
        expires_in: int | None = None,
    ) -> dict[str, Any]:
        self._state.access_token = access_token
        self._state.token_type = token_type or "Bearer"
        self._state.expires_at = time.time() + expires_in if expires_in else None
        self._state.last_error = None
        return self.status()

    def login(self) -> dict[str, Any]:
        if not settings.groww_oauth_login_url:
            raise ValueError("GROWW_OAUTH_LOGIN_URL is not configured.")

        payload = self._build_login_payload()
        request = urllib.request.Request(
            settings.groww_oauth_login_url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                raw = response.read().decode("utf-8")
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="ignore")
            self._state.last_error = f"HTTP {exc.code}: {body}"
            raise ValueError(self._state.last_error) from exc
        except urllib.error.URLError as exc:
            self._state.last_error = str(exc)
            raise ValueError(self._state.last_error) from exc

        token_payload = json.loads(raw)
        access_token = token_payload.get("access_token") or token_payload.get("token")
        if not access_token:
            self._state.last_error = f"Token missing in login response: {token_payload}"
            raise ValueError(self._state.last_error)

        token_type = token_payload.get("token_type", "Bearer")
        expires_in = token_payload.get("expires_in")
        return self.set_token(
            access_token=access_token,
            token_type=token_type,
            expires_in=int(expires_in) if expires_in else None,
        )

    def _build_login_payload(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "grant_type": settings.groww_oauth_grant_type,
        }
        optional_fields = {
            "client_id": settings.groww_oauth_client_id,
            "client_secret": settings.groww_oauth_client_secret,
            "username": settings.groww_oauth_username,
            "password": settings.groww_oauth_password,
            "refresh_token": settings.groww_oauth_refresh_token,
            "scope": settings.groww_oauth_scope,
            "audience": settings.groww_oauth_audience,
        }
        for key, value in optional_fields.items():
            if value:
                payload[key] = value
        if settings.groww_oauth_extra_json:
            payload.update(json.loads(settings.groww_oauth_extra_json))
        return payload


groww_oauth_manager = GrowwOAuthManager()
