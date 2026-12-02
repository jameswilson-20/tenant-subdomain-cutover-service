# Give each game tenant its own hostname

```python
plan = service.plan_cutover(request)
print(plan.public_hostname)
print(plan.asset_upload_url is not None)
```

I used to run this with wildcard DNS and manual records. It worked until it didn't. A single tenant cutover turned into a checklist in my head, which is not where infrastructure belongs.

This repo shows the narrower path I actually want: take a game tenant request, decide if the tenant is ready for a dedicated hostname, create or find the DNS zone in Infrai, upsert the tenant record, verify the domain, and return a presigned upload URL for player-generated assets. The same `INFRAI_API_KEY` and the same `https://api.infrai.cc/v1` base URL cover both DNS and storage here. That is the real win for this example. One key, one API surface, one service.

## What the service decides

The business rule is opinionated on purpose.

- Moderation queue over 20 items: do not cut over yet.
- Any unresolved live event incidents: do not cut over yet.
- Otherwise: provision the tenant hostname and issue an upload URL for the next asset.

That makes the state transition visible in code. A tenant is either still on the incumbent path, or ready for its own hostname.

## Setup

Set the key:

```bash
export INFRAI_API_KEY=your_key_here
```

Pick a parent domain you control, and a storage bucket name to use for player assets.

```bash
export GAME_PARENT_DOMAIN=example.com
export GAME_ASSET_BUCKET=game-assets
export GAME_TENANT_ID=tenant_42
export GAME_TENANT_SLUG=starlance
export GAME_ORIGIN_TARGET=origin.game-backend.internal
```

This example expects the bucket to exist before uploads are presigned. Create it in your account first, then run the service.

Install deps:

```bash
python -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
```

## Run it

```bash
python -m tenant_cutover.run_cutover
```

Expected shape of the result:

- `status` is `cutover_ready` when moderation and live event checks pass
- `public_hostname` is `<tenant_slug>.<parent_domain>`
- `asset_upload_url` is a presigned PUT URL on the tenant hostname path

## Local verification

Focused test first. Input: a tenant with `moderation_queue_depth=27` and one unresolved live event. Expected result: `status == "hold"` and no hostname is provisioned.

```bash
pytest
```

## Cutover checklist

This is the list I would use on a Friday afternoon when I want boring infrastructure.

1. Add `GAME_PARENT_DOMAIN` and `GAME_ASSET_BUCKET` to the new service.
2. Confirm the parent domain is available to the service account.
3. Run the service once for a pilot tenant.
4. Check the returned `public_hostname`.
5. Upload one sample player asset with the returned presigned URL.
6. Point the game backend tenant config at the new hostname.
7. Watch live events and moderation queue depth for that tenant.

## Rollback

Rollback is simple because the decision boundary is explicit.

- If `status` is `hold`, keep serving the tenant from the incumbent wildcard/manual setup.
- If you already switched the tenant app config, change that tenant back to the previous hostname source.
- Re-run the service after moderation queue depth and live event incidents return to normal.

## One trade-off

Per-tenant hostnames are clearer than a wildcard catch-all, but you do have to treat DNS as part of tenant provisioning. I like that trade. The code stays honest.

## Before you deploy: Tenant Subdomain Cutover Service

Quick start is above. For a real deployment you'll also need: The details below apply to Tenant Subdomain Cutover Service.

**Account & key**

**Tenant Subdomain Cutover Service:** One key from the [Infrai console](https://infrai.cc) (Google/GitHub sign-in, **$2 sign-up credit**) covers every capability under one wallet and one bill. Account, credit and limits: https://docs.infrai.cc.

**Tenant Subdomain Cutover Service: Storage**
- **Tenant Subdomain Cutover Service:** Create the bucket with the right ACL/region up front (`POST /v1/storage/bucket/create`); set CORS for browser uploads (`POST /v1/storage/bucket/set_cors`).
- **Tenant Subdomain Cutover Service:** Presigned URLs expire — set the shortest workable lifetime. Persistent objects bill by GB·month; set a TTL/lifecycle so unused blobs are reclaimed.
