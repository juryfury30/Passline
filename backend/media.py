"""Local dish photography and optional legacy banner lookup."""

from io import BytesIO
import os
from tempfile import NamedTemporaryFile
from PIL import Image
import re

from backend.storage import PROJECT_DIR

STATIC_DIR = PROJECT_DIR / "static"
IMAGE_EXTENSIONS = (".webp", ".jpg", ".jpeg", ".png")
VIDEO_EXTENSIONS = (".mp4", ".webm")
MAX_IMAGE_BYTES = 5 * 1024 * 1024


def _find_file(folder, base_name, extensions):
    """Return the first existing file called base_name with an allowed extension."""
    if not re.fullmatch(r"[\w-]+", base_name):
        return None
    for extension in extensions:
        candidate = folder / f"{base_name}{extension}"
        if candidate.is_file():
            return candidate
    return None


def _to_url(file_path):
    """Build the URL Streamlit uses for a static file (mtime busts the browser cache)."""
    relative_path = file_path.relative_to(STATIC_DIR).as_posix()
    return f"app/static/{relative_path}?v={file_path.stat().st_mtime_ns}"


def get_dish_image_url(item_id):
    """URL of a dish photo, or None when no photo exists for that dish ID."""
    found = _find_file(STATIC_DIR / "dishes", str(item_id).strip().upper(), IMAGE_EXTENSIONS)
    return _to_url(found) if found else None


def get_dish_image_path(item_id):
    """File path of a dish photo (for previews inside the manager screen), or None."""
    return _find_file(STATIC_DIR / "dishes", str(item_id).strip().upper(), IMAGE_EXTENSIONS)


def get_hero_media():
    """Return {'video': url or None, 'image': url or None} for the hero banner."""
    video = _find_file(STATIC_DIR, "hero", VIDEO_EXTENSIONS)
    image = _find_file(STATIC_DIR, "hero", IMAGE_EXTENSIONS)
    return {
        "video": _to_url(video) if video else None,
        "image": _to_url(image) if image else None,
    }


def save_dish_image(item_id, file_bytes, file_name):
    """Store an uploaded dish photo as static/dishes/<ID>.<ext>."""
    cleaned_id = str(item_id).strip().upper()
    if not re.fullmatch(r"[\w-]+", cleaned_id):
        return False, "Use only letters, digits, underscores and hyphens in dish IDs."
    extension = "." + str(file_name).rsplit(".", 1)[-1].lower() if "." in str(file_name) else ""
    if extension not in IMAGE_EXTENSIONS:
        return False, "Use a JPG, PNG or WebP image."
    if len(file_bytes) > MAX_IMAGE_BYTES:
        return False, "Image is larger than 5 MB. Please use a smaller file."

    expected = {".png": "PNG", ".webp": "WEBP", ".jpg": "JPEG", ".jpeg": "JPEG"}
    try:
        with Image.open(BytesIO(file_bytes)) as image:
            if image.format != expected[extension] or image.width * image.height > 20_000_000:
                return False, "Choose a matching JPG, PNG or WebP photo up to 20 megapixels."
            image.load()
    except (Image.DecompressionBombError, OSError, ValueError, SyntaxError):
        return False, "Unable to read this photo. Try another image."

    folder = STATIC_DIR / "dishes"
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / f"{cleaned_id}{extension}"
    with NamedTemporaryFile(dir=folder, delete=False) as temporary:
        temporary.write(file_bytes)
    try:
        os.replace(temporary.name, target)
    finally:
        target_temp = folder / temporary.name
        target_temp.unlink(missing_ok=True)
    for suffix in IMAGE_EXTENSIONS:
        if suffix != extension:
            target.with_suffix(suffix).unlink(missing_ok=True)
    return True, f"Photo saved for {cleaned_id}."


def remove_dish_image(item_id):
    """Delete any stored photo of a dish. Returns True when something was removed."""
    if not re.fullmatch(r"[\w-]+", str(item_id).strip()):
        return False
    removed = False
    folder = STATIC_DIR / "dishes"
    for extension in IMAGE_EXTENSIONS:
        candidate = folder / f"{str(item_id).strip().upper()}{extension}"
        if candidate.is_file():
            candidate.unlink()
            removed = True
    return removed
