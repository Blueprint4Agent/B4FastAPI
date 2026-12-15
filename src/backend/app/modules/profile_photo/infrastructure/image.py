from io import BytesIO

from PIL import Image, ImageOps, UnidentifiedImageError
from starlette.concurrency import run_in_threadpool

from app.modules.profile_photo.exceptions import InvalidPhoto

from ..domain.storage import PhotoEncoder


def normalize_image(data: bytes) -> bytes:
    try:
        with Image.open(BytesIO(data), formats=["PNG", "JPEG", "WEBP", "GIF"]) as source:
            if source.width * source.height > 16_000_000:
                raise ValueError("pixel bound")
            source.load()
            image = ImageOps.exif_transpose(source)
            image.thumbnail((512, 512), Image.Resampling.LANCZOS)
            image = image.convert("RGBA")
            image.info.clear()
            output = BytesIO()
            image.save(output, "WEBP", quality=82, exif=b"", xmp=b"", icc_profile=b"")
            return output.getvalue()
    except (ValueError, OSError, SyntaxError, UnidentifiedImageError, Image.DecompressionBombError):
        raise InvalidPhoto() from None


class WebPEncoder(PhotoEncoder):
    async def encode(self, data: bytes) -> bytes:
        return await run_in_threadpool(normalize_image, data)
