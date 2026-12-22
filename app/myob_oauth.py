from __future__ import annotations

import hashlib
import os
import re
import sqlite3
import stat
import time
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path

import httpx

from .config import Settings


class MyobOAuthError(RuntimeError):
    pass


@dataclass(frozen=True)
class Grant:
    access_token: str = field(repr=False)
    refresh_token: str = field(repr=False)
    expires_at: int


def _is_token(value: object) -> bool:
    return isinstance(value, str) and re.fullmatch(r"[\x21-\x7e]+", value) is not None


class MyobOAuthStore:
    def __init__(self, settings: Settings):
        self.base = _https_url(settings.myob_base_url)
        if self.base.query:
            raise MyobOAuthError("MYOB_BASE_URL cannot contain a query.")
        self.client_id = settings.myob_oauth_client_id
        self.client_secret = settings.myob_oauth_client_secret
        if not self.client_id or not self.client_secret:
            raise MyobOAuthError("Set MYOB_OAUTH_CLIENT_ID and MYOB_OAUTH_CLIENT_SECRET.")
        client_id, separator, tenant = self.client_id.partition("@")
        if not client_id or not separator or not tenant or "@" in tenant or tenant != settings.myob_company:
            raise MyobOAuthError("The MYOB OAuth client ID must end with one @tenant matching MYOB_COMPANY.")
        if set(settings.myob_oauth_scope.split()) != {"api", "offline_access"}:
            raise MyobOAuthError("Label Station requires MYOB_OAUTH_SCOPE='api offline_access'.")
        self.token_db = settings.myob_oauth_token_db or settings.data_dir / "myob-oauth" / "connection.db"
        identity = "\n".join((str(self.base).rstrip("/"), self.client_id, tenant))
        self.identity = hashlib.sha256(identity.encode()).hexdigest()
        self.token_url = f"{str(self.base).rstrip('/')}/identity/connect/token"

    def assert_origin(self, url: httpx.URL) -> None:
        target = _https_url(url)
        if (target.host, target.port) != (self.base.host, self.base.port):
            raise MyobOAuthError("Refusing a MYOB OAuth request to a different origin.")

    def _ensure_private_file(self, path: Path) -> None:
        path.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
        try:
            fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        except FileExistsError:
            pass
        else:
            os.close(fd)
        info = path.lstat()
        if not stat.S_ISREG(info.st_mode) or info.st_mode & 0o077 or info.st_uid != os.geteuid():
            raise MyobOAuthError("The MYOB OAuth token database must be an owner-only regular file (chmod 600).")

    @contextmanager
    def _transaction(self):
        db = None
        try:
            self._ensure_private_file(self.token_db)
            db = sqlite3.connect(self.token_db, timeout=18)
            with db:
                # Hold the SQLite write lock through exchange and commit. The CLI
                # and the app must not redeem the same rotating token concurrently.
                db.execute("BEGIN IMMEDIATE")
                db.execute(
                    """CREATE TABLE IF NOT EXISTS myob_oauth_grant (
                       id INTEGER PRIMARY KEY CHECK (id = 1), identity TEXT NOT NULL,
                       access_token TEXT NOT NULL, refresh_token TEXT NOT NULL,
                       expires_at INTEGER NOT NULL, scope TEXT NOT NULL)"""
                )
                row = db.execute(
                    "SELECT identity, access_token, refresh_token, expires_at, scope FROM myob_oauth_grant WHERE id = 1"
                ).fetchone()
                if row and (row[0] != self.identity or set(row[4].split()) != {"api", "offline_access"}):
                    raise MyobOAuthError("The token database belongs to another MYOB application, tenant or scope.")
                yield db, Grant(*row[1:4]) if row else None
        except (OSError, sqlite3.Error):
            raise MyobOAuthError("Could not use the MYOB OAuth token database. Check its permissions and availability.") from None
        finally:
            if db is not None:
                db.close()

    def _save(self, db: sqlite3.Connection, grant: Grant) -> None:
        db.execute(
            "INSERT OR REPLACE INTO myob_oauth_grant VALUES (1, ?, ?, ?, ?, 'api offline_access')",
            (self.identity, grant.access_token, grant.refresh_token, grant.expires_at),
        )

    def _exchange(self, client: httpx.Client, previous: Grant | None, **parameters: str) -> Grant:
        try:
            request = client.build_request(
                "POST", self.token_url, timeout=15,
                data={"client_id": self.client_id, "client_secret": self.client_secret, **parameters},
            )
            request.headers.pop("cookie", None)
            response = client.send(request, follow_redirects=False)
        except httpx.RequestError:
            raise MyobOAuthError("Could not securely reach the MYOB OAuth token endpoint.") from None
        try:
            payload = response.json()
        except ValueError:
            payload = None
        if not response.is_success:
            code = payload.get("error") if isinstance(payload, dict) else None
            if code == "invalid_grant" and previous:
                raise MyobOAuthError("MYOB rejected the refresh token. Reconnect using a new token database.")
            hints = {
                "invalid_client": "MYOB rejected the OAuth client credentials. Check the Connected Application and secret expiry.",
                "invalid_grant": "MYOB rejected the API user's initial OAuth credentials or grant eligibility.",
                "unauthorized_client": "Check that the MYOB Connected Application uses Resource Owner Password Credentials.",
                "invalid_scope": "MYOB rejected the OAuth scope. Check api and offline_access on the Connected Application.",
            }
            message = hints.get(code) if isinstance(code, str) else None
            raise MyobOAuthError(message or f"MYOB OAuth token request failed (HTTP {response.status_code}).")
        if not isinstance(payload, dict):
            raise MyobOAuthError("MYOB OAuth returned an invalid token response.")
        access = payload.get("access_token")
        refresh = payload.get("refresh_token") or (previous.refresh_token if previous else None)
        expires = payload.get("expires_in")
        scope = payload.get("scope", "api offline_access")
        if (
            str(payload.get("token_type", "")).lower() != "bearer" or not _is_token(access)
            or not isinstance(expires, (str, int)) or not re.fullmatch(r"[0-9]{1,9}", str(expires))
            or int(expires) <= 0
        ):
            raise MyobOAuthError("MYOB OAuth did not return a usable bearer token and expiry.")
        if not _is_token(refresh):
            raise MyobOAuthError("MYOB did not return a refresh token. Check the offline_access scope.")
        if not isinstance(scope, str) or set(scope.split()) != {"api", "offline_access"}:
            raise MyobOAuthError("The MYOB server returned a different scope from api offline_access.")
        return Grant(access, refresh, int(time.time() * 1000) + int(expires) * 1000)

    def connect(self, client: httpx.Client, username: str, password: str) -> None:
        if not username or not password:
            raise MyobOAuthError("Set MYOB_USERNAME and MYOB_PASSWORD for the initial OAuth connection.")
        with self._transaction() as (db, previous):
            if previous:
                raise MyobOAuthError("A grant already exists. Use status or probe. To reconnect, set a new token database path.")
            self._save(db, self._exchange(
                client, None, grant_type="password", username=username, password=password, scope="api offline_access",
            ))

    def status(self) -> int | None:
        with self._transaction() as (_, grant):
            return grant.expires_at if grant else None

    def access_token(self, client: httpx.Client, *, rejected: str | None = None, force: bool = False) -> str:
        with self._transaction() as (db, grant):
            if grant is None:
                raise MyobOAuthError("Label Station is not connected to MYOB OAuth. Run python -m app.myob_oauth_cli connect.")
            if not force and grant.access_token != rejected and grant.expires_at > time.time() * 1000 + 60_000:
                return grant.access_token
            updated = self._exchange(client, grant, grant_type="refresh_token", refresh_token=grant.refresh_token)
            self._save(db, updated)
            return updated.access_token


def _https_url(value: str | httpx.URL) -> httpx.URL:
    try:
        url = httpx.URL(value)
    except (httpx.InvalidURL, ValueError):
        raise MyobOAuthError("MYOB OAuth requires a valid HTTPS URL.") from None
    if url.scheme != "https" or not url.host or url.userinfo or url.fragment:
        raise MyobOAuthError("MYOB OAuth requires an HTTPS URL without embedded credentials or a fragment.")
    return url
