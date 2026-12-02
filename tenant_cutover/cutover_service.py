import os
from typing import Any

from .infrai_client import InfraiClient, InfraiError
from .tenant_models import CutoverPlan, CutoverRequest


class TenantCutoverService:
    def __init__(self, infrai: InfraiClient | None = None):
        self.infrai = infrai or InfraiClient()
        self.parent_domain = os.environ.get("GAME_PARENT_DOMAIN", "example.com")
        self.asset_bucket = os.environ.get("GAME_ASSET_BUCKET", "game-assets")

    def plan_cutover(self, request: CutoverRequest) -> CutoverPlan:
        unresolved_incidents = [event for event in request.live_events if event.incident_open]
        if request.moderation.pending_items > 20:
            return CutoverPlan(
                tenant_id=request.tenant.tenant_id,
                status="hold",
                reason="moderation backlog too high",
            )
        if unresolved_incidents:
            return CutoverPlan(
                tenant_id=request.tenant.tenant_id,
                status="hold",
                reason="live event incident still open",
            )

        hostname = f"{request.tenant.tenant_slug}.{self.parent_domain}"
        zone_id = self._ensure_zone(self.parent_domain)
        self.infrai.dns_record_upsert(
            zone_id=zone_id,
            record_type="CNAME",
            name=request.tenant.tenant_slug,
            content=request.tenant.origin_target,
            ttl=300,
            metadata={"tenant_id": request.tenant.tenant_id},
        )
        self.infrai.dns_domain_verify(self.parent_domain)

        object_key = f"tenants/{request.tenant.tenant_id}/assets/{request.asset.asset_key}"
        presign = self.infrai.storage_object_presign(
            bucket=self.asset_bucket,
            key=object_key,
            op="put",
            expires_seconds=900,
            content_type=request.asset.content_type,
            max_bytes=request.asset.max_bytes,
            idempotency_key=f"tenant-cutover:{request.tenant.tenant_id}:{request.asset.asset_key}",
        )
        upload_url = self._extract_url(presign.get("data", {}))

        return CutoverPlan(
            tenant_id=request.tenant.tenant_id,
            status="cutover_ready",
            reason="tenant hostname provisioned",
            public_hostname=hostname,
            asset_upload_url=upload_url,
            asset_key=object_key,
        )

    def _ensure_zone(self, domain: str) -> str:
        try:
            found = self.infrai.dns_domain_get(domain)
            return self._extract_zone_id(found.get("data", {}))
        except InfraiError:
            created = self.infrai.dns_domain_add(domain, metadata={"managed_by": "tenant_cutover"})
            return self._extract_zone_id(created.get("data", {}))

    @staticmethod
    def _extract_zone_id(data: dict[str, Any]) -> str:
        for key in ("zone_id", "id"):
            value = data.get(key)
            if isinstance(value, str) and value:
                return value
        raise ValueError("zone_id missing from response data")

    @staticmethod
    def _extract_url(data: dict[str, Any]) -> str:
        for key in ("url", "presigned_url"):
            value = data.get(key)
            if isinstance(value, str) and value:
                return value
        raise ValueError("presigned url missing from response data")
