"""Turning an uploaded picture into a small, safe JPEG for a profile.

Phone photos are often 3–8 MB. We shrink each one to the size the page shows
(a 256px square for a profile picture, 1200×400 for a cover), which keeps it
tiny enough to store in the database. Saving a fresh JPEG also drops the hidden
details phones attach to photos, such as the GPS spot where it was taken.
"""
import warnings
from io import BytesIO

from PIL import Image, ImageOps

# The largest upload we accept, before shrinking. Big enough for any phone photo.
MAX_UPLOAD_BYTES = 10 * 1024 * 1024

SIZES = {"avatar": (256, 256), "cover": (1200, 400)}

# Refuse pictures with absurd dimensions: a tiny file can claim to be enormous
# and use up all the server's memory when opened (a "decompression bomb").
Image.MAX_IMAGE_PIXELS = 40_000_000


class BadPhoto(ValueError):
    """The upload wasn't a picture we can use."""


def shrink(file, kind):
    """Return JPEG bytes for this upload, cropped to fit `kind`, or raise BadPhoto."""
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            image = Image.open(file, formats=["JPEG", "PNG", "WEBP", "GIF"])
            image = ImageOps.exif_transpose(image)  # phones store "this way up" separately
            image = image.convert("RGB")
            image = ImageOps.fit(image, SIZES[kind], Image.Resampling.LANCZOS)
    except Exception as error:  # Pillow raises many kinds of error for a broken file
        raise BadPhoto from error
    out = BytesIO()
    image.save(out, "JPEG", quality=85, optimize=True)
    return out.getvalue()
