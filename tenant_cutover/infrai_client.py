import os
import time
from typing import Any
from urllib.parse import urlencode

import requests


class InfraiError(Exception):
    def __init__(self, code: str, error: dict[str, Any], status_code: int):
        super().__init__(f"{code} ({status_code})")
        self.code = code
        self.error = error
        self.status_code = status_code


class InfraiClient:
    def __init__(self, api_key: str | None = None, base_url: str = "https://api.infrai.cc/v1"):
        self.api_key = api_key or os.environ["INFRAI_API_KEY"]
        self.base_url = base_url.rstrip("/")
        self.session = requests.Session()

    def _request(
        self,
        method: str,
        path: str,
        *,
        json_body: dict[str, Any] | None = None,
        query: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        url = f"{self.base_url}{path}"
        if query:
            url = f"{url}?{urlencode(query)}"

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

        for attempt in range(3):
            response = self.session.request(method=method, url=url, json=json_body, headers=headers, timeout=30)
            env = response.json()
            if env.get("ok"):
                return env

            if response.status_code == 429 and attempt < 2:
                retry_after = response.headers.get("Retry-After")
                sleep_seconds = float(retry_after) if retry_after else 0.5 * (2**attempt)
                time.sleep(sleep_seconds)
                continue

            error = env.get("error") or {"code": "UNKNOWN_ERROR"}
            raise InfraiError(error.get("code", "UNKNOWN_ERROR"), error, response.status_code)

        raise RuntimeError("unreachable")

    def dns_domain_get(self, domain: str) -> dict[str, Any]:
        return self._request("GET", "/dns/domain/get", query={"domain": domain})

    def dns_domain_add(
        self,
        domain: str,
        *,
        vendor: str | None = None,
        account_id: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        body: dict[str, Any] = {"domain": domain}
        if vendor is not None:
            body["vendor"] = vendor
        if account_id is not None:
            body["account_id"] = account_id
        if metadata is not None:
            body["metadata"] = metadata
        return self._request("POST", "/dns/domain/add", json_body=body)

    def dns_record_upsert(
        self,
        *,
        zone_id: str,
        record_type: str,
        name: str,
        content: str,
        ttl: int | None = None,
        proxied: bool | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        body: dict[str, Any] = {
            "zone_id": zone_id,
            "record_type": record_type,
            "name": name,
            "content": content,
        }
        if ttl is not None:
            body["ttl"] = ttl
        if proxied is not None:
            body["proxied"] = proxied
        if metadata is not None:
            body["metadata"] = metadata
        return self._request("PUT", "/dns/record/upsert", json_body=body)

    def dns_domain_verify(self, domain: str) -> dict[str, Any]:
        return self._request("POST", "/dns/domain/verify", json_body={"domain": domain})

    def storage_object_presign(
        self,
        *,
        bucket: str,
        key: str,
        op: str,
        expires_seconds: int,
        content_type: str | None = None,
        max_bytes: int | None = None,
        response_disposition: str | None = None,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        body: dict[str, Any] = {
            "op": op,
            "expires_seconds": expires_seconds,
        }
        if content_type is not None:
            body["content_type"] = content_type
        if max_bytes is not None:
            body["max_bytes"] = max_bytes
        if response_disposition is not None:
            body["response_disposition"] = response_disposition
        if idempotency_key is not None:
            body["idempotency_key"] = idempotency_key
        return self._request(
            "POST",
            f"/storage/object/presign/{bucket}/{key}",
            json_body=body,
        )
