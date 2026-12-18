"""Supabase API calls authenticated as the current Energywise user."""

import json
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen
from uuid import UUID


class AccountError(Exception):
    """A hosted account or workspace operation could not be completed."""


class AccountAPI:
    def __init__(self, url, public_key):
        endpoint = urlsplit(url)
        if endpoint.scheme != "https" or not endpoint.hostname or not endpoint.hostname.endswith(".supabase.co"):
            raise AccountError("Invalid account service URL.")
        if endpoint.netloc != endpoint.hostname or endpoint.path not in ("", "/") or endpoint.query or endpoint.fragment:
            raise AccountError("Invalid account service URL.")
        self.url = url.rstrip("/")
        self.public_key = public_key

    def request(self, method, path, *, data=None, token=None, extra_headers=None, raw=False):
        headers = {"apikey": self.public_key, "Content-Type": "application/json"}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        headers.update(extra_headers or {})
        if data is not None and not isinstance(data, bytes):
            data = json.dumps(data, allow_nan=False).encode()
        try:
            with urlopen(Request(self.url + path, data=data, headers=headers, method=method), timeout=12) as response:
                body = response.read()
                return body if raw else json.loads(body) if body else None
        except HTTPError as error:
            if error.code in (401, 403):
                raise AccountError("Access denied. Sign in again and retry.") from None
            if error.code == 409:
                raise AccountError("This workspace changed elsewhere. Refresh it and retry.") from None
            if error.code == 429:
                raise AccountError("Too many requests. Wait a moment and retry.") from None
            raise AccountError("The account service could not complete the request.") from None
        except (URLError, TimeoutError, ValueError):
            raise AccountError("The account service is temporarily unavailable.") from None

    def sign_in(self, email, password):
        return self.request("POST", "/auth/v1/token?grant_type=password", data={"email": email, "password": password})

    def refresh(self, refresh_token):
        return self.request("POST", "/auth/v1/token?grant_type=refresh_token", data={"refresh_token": refresh_token})

    def workspace(self, token):
        return self.request("GET", "/rest/v1/energywise_workspaces?select=records,billing_settings,appliances,revision", token=token)

    def save(self, token, account_id, revision, data):
        if revision is None:
            self.request("POST", "/rest/v1/energywise_workspaces", token=token, data=data)
            return
        query = urlencode({"account_id": f"eq.{UUID(account_id)}", "revision": f"eq.{revision}", "select": "revision"})
        result = self.request(
            "PATCH", "/rest/v1/energywise_workspaces?" + query, token=token,
            data=dict(data, revision=revision + 1), extra_headers={"Prefer": "return=representation"},
        )
        if result != [{"revision": revision + 1}]:
            raise AccountError("This workspace changed elsewhere. Refresh it and retry.")

    def photos(self, token, account_id):
        return self.request(
            "POST", "/storage/v1/object/list/energywise-bill-photos", token=token,
            data={"prefix": str(UUID(account_id)) + "/", "limit": 100},
        )

    def photo(self, token, account_id, name):
        import re
        if re.fullmatch(r"[0-9a-f]{64}\.(png|jpg)", name) is None:
            raise AccountError("Invalid bill photo name.")
        return self.request(
            "GET", f"/storage/v1/object/authenticated/energywise-bill-photos/{UUID(account_id)}/{name}",
            raw=True, token=token,
        )

    def save_photo(self, token, account_id, content, mime):
        import hashlib
        suffix = {"image/png": "png", "image/jpeg": "jpg"}[mime]
        name = hashlib.sha256(content).hexdigest() + "." + suffix
        self.request(
            "POST", f"/storage/v1/object/energywise-bill-photos/{UUID(account_id)}/{name}",
            data=content, token=token, extra_headers={"Content-Type": mime},
        )
