import io

from django.core.exceptions import ValidationError
from PIL import Image, ImageOps

MAX_UPLOAD = 8 * 1024 * 1024
MAX_PIXELS = 40_000_000
SIZE = 400


def to_avatar(upload):
    """Any reasonable photo in, a small square WebP out (re-encoding also strips EXIF/GPS)."""
    if upload.size > MAX_UPLOAD:
        raise ValidationError("That photo is over 8 MB. Pick a smaller one.")
    try:
        upload.seek(0)
        with Image.open(upload) as image:
            if image.width * image.height > MAX_PIXELS:
                raise ValidationError("That photo is too large. Pick a smaller one.")
            image = ImageOps.exif_transpose(image).convert("RGB")
            image = ImageOps.fit(image, (SIZE, SIZE), Image.Resampling.LANCZOS)
    except (OSError, SyntaxError, ValueError, Image.DecompressionBombError):
        raise ValidationError("That file isn't a photo we can read. Try a JPG or PNG.")
    buffer = io.BytesIO()
    image.save(buffer, "WEBP", quality=82)
    return buffer.getvalue()
