from __future__ import annotations

import time
import inspect
from typing import Awaitable, Callable

import httpx


SaveTokensFunc = Callable[[ImgurTokens], Awaitable[None] | None]


class ImgurTokens:
    def __init__(self, access_token: str, refresh_token: str):
        self.access_token = access_token
        self.refresh_token = refresh_token
        self.updated_at = int(time.time())


class ImgurClient:
    def __init__(
        self,
        base_url: str,
        client_id: str,
        client_secret: str,
        tokens: ImgurTokens,
        save_tokens: SaveTokensFunc,
    ):
        self.base_url = base_url.rstrip("/")
        self.client_id = client_id
        self.client_secret = client_secret
        self.tokens = tokens
        self.save_tokens = save_tokens

    async def _auth_headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.tokens.access_token}"}

    async def _refresh(self):
        async with httpx.AsyncClient(timeout=20) as client:
            r = await client.post(
                "https://api.imgur.com/oauth2/token",
                data={
                    "client_id": self.client_id,
                    "client_secret": self.client_secret,
                    "grant_type": "refresh_token",
                    "refresh_token": self.tokens.refresh_token,
                },
            )
            r.raise_for_status()
            data = r.json()
            # Imgur returns: access_token, refresh_token, expires_in, token_type, account_username, ...
            self.tokens.access_token = data["access_token"]
            if "refresh_token" in data and data["refresh_token"]:
                self.tokens.refresh_token = data["refresh_token"]
            self.tokens.updated_at = int(time.time())
            result = self.save_tokens(self.tokens)
            if inspect.isawaitable(result):
                await result

    async def _authed_request(self, method: str, url: str, **kwargs):
        # Try once with current token; if 401, refresh and retry once
        async with httpx.AsyncClient(timeout=60) as client:
            headers = kwargs.pop("headers", {})
            headers |= await self._auth_headers()
            resp = await client.request(method, url, headers=headers, **kwargs)
            if resp.status_code == 401:
                await self._refresh()
                headers = kwargs.pop("headers", {})
                headers |= await self._auth_headers()
                resp = await client.request(method, url, headers=headers, **kwargs)
            resp.raise_for_status()
            return resp

    async def upload_image(
        self, filename: str, content: bytes, album: str | None = None
    ):
        # POST /3/upload  (or /3/image — both accepted)
        files = {"image": (filename or "upload.png", content)}
        data = {}
        if album:
            data["album"] = album
        resp = await self._authed_request(
            "POST", f"{self.base_url}/upload", files=files, data=data
        )
        d = resp.json()["data"]
        # returns: id, link, deletehash (still provided even when authed)
        return {"id": d["id"], "link": d["link"], "deletehash": d.get("deletehash")}

    async def delete_image(self, image_id_or_deletehash: str):
        # For authenticated uploads, you can DELETE by *id* or *deletehash*
        await self._authed_request(
            "DELETE", f"{self.base_url}/image/{image_id_or_deletehash}"
        )
