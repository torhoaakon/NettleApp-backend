from __future__ import annotations

from io import BytesIO
from typing import Literal, Tuple

from PIL import Image

AllowedContent = Literal["image/jpeg", "image/png", "image/webp"]

ALLOWED_TYPES: set[str] = {"image/jpeg", "image/png", "image/webp"}
# Tweak as desired per size
QUALITY_BY_SIZE = {"small": 85, "medium": 85, "large": 85}
FORMAT = "JPEG"
# FORMAT = "WEBP"  # "WEBP" or "JPEG"
EXT = ".webp" if FORMAT == "WEBP" else ".jpg"


def _to_rgb(img: Image.Image) -> Image.Image:
    # Normalize modes so we can save JPEG/WEBP
    if img.mode in ("RGBA", "LA"):
        bg = Image.new("RGBA", img.size, (255, 255, 255, 255))
        bg.paste(img, (0, 0), img)
        return bg.convert("RGB")
    if img.mode not in ("RGB", "L"):
        return img.convert("RGB")
    return img


def resize_one(content: bytes, max_px: int, quality: int) -> Tuple[bytes, str]:
    """Resize keeping aspect ratio; longest side <= max_px. Returns (bytes, ext)."""
    with Image.open(BytesIO(content)) as im:
        im = _to_rgb(im)
        im.thumbnail((max_px, max_px), Image.LANCZOS)
        out = BytesIO()
        save_kwargs = {"quality": quality, "optimize": True}
        if FORMAT == "WEBP":
            save_kwargs["method"] = 6  # better compression
        im.save(out, FORMAT, **save_kwargs)
        return out.getvalue(), EXT


def make_variants(content: bytes) -> dict:
    """
    Produce small/medium/large variants.
    Returns: {"small": {"bytes":..., "ext":".webp"}, ...}
    """
    targets = {
        "small": 320,
        "medium": 640,
        "large": 1024,  # your “original” cap
    }
    out: dict[str, dict] = {}
    for label, px in targets.items():
        b, ext = resize_one(content, px, QUALITY_BY_SIZE[label])
        out[label] = {"bytes": b, "ext": ext}
    return out
