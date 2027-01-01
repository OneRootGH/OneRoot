"""Reviewed photos from the owner's existing product image library."""

import json
from pathlib import Path

PRODUCT_PHOTOS = json.loads(
    (Path(__file__).parent / "static" / "product-photos" / "manifest.json").read_text()
)


def reviewed_product_photo(product_id, existing_url):
    """Fill missing illustrations without replacing an uploaded product photo."""
    placeholder = not existing_url or any(
        token in existing_url.lower()
        for token in ("catalog-images", "placeholder", "iconify", "oneroot-icon")
    )
    filename = PRODUCT_PHOTOS.get(product_id)
    if placeholder and filename:
        return f"/static/product-photos/{filename}"
    return None
