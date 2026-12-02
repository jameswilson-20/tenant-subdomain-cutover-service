from tenant_cutover.cutover_service import TenantCutoverService
from tenant_cutover.tenant_models import AssetRequest, CutoverRequest, LiveEvent, ModerationQueue, TenantProfile


class FakeInfraiClient:
    def __init__(self):
        self.calls = []

    def dns_domain_get(self, domain: str):
        self.calls.append(("dns_domain_get", domain))
        return {"ok": True, "data": {"zone_id": "zone_123"}, "error": None, "metadata": {}}

    def dns_domain_add(self, domain: str, **kwargs):
        self.calls.append(("dns_domain_add", domain, kwargs))
        return {"ok": True, "data": {"zone_id": "zone_123"}, "error": None, "metadata": {}}

    def dns_record_upsert(self, **kwargs):
        self.calls.append(("dns_record_upsert", kwargs))
        return {"ok": True, "data": {"record_id": "rec_1"}, "error": None, "metadata": {}}

    def dns_domain_verify(self, domain: str):
        self.calls.append(("dns_domain_verify", domain))
        return {"ok": True, "data": {"domain": domain}, "error": None, "metadata": {}}

    def storage_object_presign(self, **kwargs):
        self.calls.append(("storage_object_presign", kwargs))
        return {
            "ok": True,
            "data": {"url": "https://uploads.example.test/put"},
            "error": None,
            "metadata": {},
        }


def test_holds_cutover_when_moderation_or_live_event_is_unhealthy():
    fake = FakeInfraiClient()
    service = TenantCutoverService(infrai=fake)
    request = CutoverRequest(
        tenant=TenantProfile(
            tenant_id="tenant_9",
            tenant_slug="nightshift",
            origin_target="origin.game-backend.internal",
        ),
        moderation=ModerationQueue(pending_items=27),
        live_events=[LiveEvent(event_name="double_xp", incident_open=True)],
        asset=AssetRequest(asset_key="spray.png", content_type="image/png", max_bytes=4096),
    )

    plan = service.plan_cutover(request)

    assert plan.status == "hold"
    assert plan.reason == "moderation backlog too high"
    assert plan.public_hostname is None
    assert fake.calls == []


def test_provisions_hostname_and_presigned_asset_url_when_tenant_is_ready():
    fake = FakeInfraiClient()
    service = TenantCutoverService(infrai=fake)
    request = CutoverRequest(
        tenant=TenantProfile(
            tenant_id="tenant_42",
            tenant_slug="starlance",
            origin_target="origin.game-backend.internal",
        ),
        moderation=ModerationQueue(pending_items=3),
        live_events=[LiveEvent(event_name="launch_weekend", incident_open=False)],
        asset=AssetRequest(asset_key="banner.png", content_type="image/png", max_bytes=5242880),
    )

    plan = service.plan_cutover(request)

    assert plan.status == "cutover_ready"
    assert plan.public_hostname == "starlance.example.com"
    assert plan.asset_upload_url == "https://uploads.example.test/put"
    assert [call[0] for call in fake.calls] == [
        "dns_domain_get",
        "dns_record_upsert",
        "dns_domain_verify",
        "storage_object_presign",
    ]
