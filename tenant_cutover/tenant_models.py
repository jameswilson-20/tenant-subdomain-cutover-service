from pydantic import BaseModel, Field


class LiveEvent(BaseModel):
    event_name: str
    incident_open: bool = False


class ModerationQueue(BaseModel):
    pending_items: int = Field(ge=0)


class AssetRequest(BaseModel):
    asset_key: str
    content_type: str
    max_bytes: int = Field(gt=0)


class TenantProfile(BaseModel):
    tenant_id: str
    tenant_slug: str
    origin_target: str


class CutoverRequest(BaseModel):
    tenant: TenantProfile
    moderation: ModerationQueue
    live_events: list[LiveEvent]
    asset: AssetRequest


class CutoverPlan(BaseModel):
    tenant_id: str
    status: str
    reason: str
    public_hostname: str | None = None
    asset_upload_url: str | None = None
    asset_key: str | None = None
