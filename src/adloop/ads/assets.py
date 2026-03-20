"""Image asset upload for Google Ads — used for Performance Max campaigns."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from adloop.config import AdLoopConfig

_MAX_IMAGE_SIZE = 5 * 1024 * 1024  # 5 MB
_ALLOWED_CONTENT_TYPES = {"image/jpeg", "image/png", "image/gif"}


def upload_image_asset(
    config: AdLoopConfig,
    *,
    customer_id: str = "",
    image_url: str = "",
    asset_name: str = "",
) -> dict:
    """Download an image from a URL and create a Google Ads Image Asset.

    Returns the asset_id for use in draft_asset_group(image_asset_ids=[...]).
    Max file size: 5 MB. Formats: JPEG, PNG, GIF.
    """
    import urllib.error
    import urllib.request

    if not image_url:
        return {"error": "image_url is required"}

    # Download image
    try:
        req = urllib.request.Request(image_url)
        req.add_header("User-Agent", "AdLoop-ImageUpload/1.0")
        resp = urllib.request.urlopen(req, timeout=30)
        content_type = resp.headers.get("Content-Type", "").split(";")[0].strip()
        if content_type not in _ALLOWED_CONTENT_TYPES:
            return {
                "error": f"Unsupported image format: {content_type}. "
                f"Must be one of: {', '.join(sorted(_ALLOWED_CONTENT_TYPES))}"
            }
        data = resp.read()
    except urllib.error.HTTPError as e:
        return {"error": f"Failed to download image: HTTP {e.code}"}
    except Exception as e:
        return {"error": f"Failed to download image: {e}"}

    if len(data) > _MAX_IMAGE_SIZE:
        return {
            "error": f"Image too large: {len(data) / 1024 / 1024:.1f} MB "
            f"(max {_MAX_IMAGE_SIZE / 1024 / 1024:.0f} MB)"
        }

    # Upload to Google Ads
    from adloop.ads.client import get_ads_client, normalize_customer_id

    client = get_ads_client(config)
    cid = normalize_customer_id(customer_id)

    asset_operation = client.get_type("AssetOperation")
    asset = asset_operation.create
    asset.type_ = client.enums.AssetTypeEnum.IMAGE
    asset.image_asset.data = data
    if asset_name:
        asset.name = asset_name
    else:
        # Derive name from URL filename
        from urllib.parse import urlparse

        path = urlparse(image_url).path
        asset.name = path.rsplit("/", 1)[-1] or "image_asset"

    service = client.get_service("AssetService")
    response = service.mutate_assets(
        customer_id=cid, operations=[asset_operation]
    )

    resource_name = response.results[0].resource_name
    # Extract asset ID from resource name (customers/{cid}/assets/{id})
    asset_id = resource_name.rsplit("/", 1)[-1]

    return {
        "resource_name": resource_name,
        "asset_id": asset_id,
        "message": (
            f"Image asset created. Use asset_id '{asset_id}' in "
            f"draft_asset_group(image_asset_ids=['{asset_id}'])."
        ),
    }
