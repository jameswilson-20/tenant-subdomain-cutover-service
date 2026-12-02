import os

from .cutover_service import TenantCutoverService
from .tenant_models import AssetRequest, CutoverRequest, LiveEvent, ModerationQueue, TenantProfile


def main() -> None:
    service = TenantCutoverService()
    request = CutoverRequest(
        tenant=TenantProfile(
            tenant_id=os.environ["GAME_TENANT_ID"],
            tenant_slug=os.environ["GAME_TENANT_SLUG"],
            origin_target=os.environ["GAME_ORIGIN_TARGET"],
        ),
        moderation=ModerationQueue(pending_items=3),
        live_events=[LiveEvent(event_name="launch_weekend", incident_open=False)],
        asset=AssetRequest(
            asset_key="banner.png",
            content_type="image/png",
            max_bytes=5242880,
        ),
    )
    plan = service.plan_cutover(request)
    print(plan.model_dump_json(indent=2))


if __name__ == "__main__":
    main()
