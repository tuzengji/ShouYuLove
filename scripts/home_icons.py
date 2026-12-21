"""Render responsive project icons once and reuse the verified, immutable WebPs."""
import hashlib
import inspect
import io
import json
import re
from pathlib import Path

from PIL import Image, features

SIZES = (160, 224, 320)


def encode(master: bytes, size: int) -> bytes:
    """Trim the transparent margins, then centre the mark on the square."""
    mark = Image.open(io.BytesIO(master)).convert("RGBA")
    bounds = mark.getchannel("A").point(lambda value: 255 if value >= 128 else 0).getbbox()
    if not bounds:
        raise ValueError("Empty icon")
    mark = mark.crop(bounds)
    scale = size / max(mark.size)
    mark = mark.resize((round(mark.width * scale), round(mark.height * scale)), Image.Resampling.LANCZOS)
    picture = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    picture.paste(mark, ((size - mark.width) // 2, (size - mark.height) // 2), mark)
    data = io.BytesIO()
    picture.save(data, "WEBP", quality=92, method=6)
    return data.getvalue()


# A change to the crop, resampling, compression or either library invalidates old renders.
RECIPE = hashlib.sha256(inspect.getsource(encode).encode()).hexdigest()
ENCODER = f"Pillow {Image.__version__}, WebP {features.version('webp')}, {RECIPE}"


def load_index(path: Path) -> dict:
    try:
        index = json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, ValueError):
        return {}
    if not isinstance(index, dict) or index.get("encoder") != ENCODER:
        return {}
    icons = index.get("icons")
    if not isinstance(icons, dict):
        return {}
    return {key: value for key, value in icons.items() if isinstance(value, dict)}


def save_index(path: Path, icons: dict) -> None:
    text = json.dumps({"encoder": ENCODER, "icons": icons}, indent=2, sort_keys=True) + "\n"
    if not path.exists() or path.read_text(encoding="utf-8") != text:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")


def filename(project_id, size, digest):
    # Keep previously shipped 320px URLs working, even for old browser caches.
    stem = project_id if size == 320 else f"{project_id}-{size}"
    return f"next-icon-{stem}.{digest[:10]}.webp"


def render(project_id, master, assets, cached):
    """An index hit still needs an intact file. Only regenerate missing or invalid sizes."""
    record = {"master": hashlib.sha256(master).hexdigest()}
    if cached.get("master") != record["master"]:
        cached = {}
    result = {}
    for size in SIZES:
        digest = cached.get(str(size), "")
        data = None
        if isinstance(digest, str) and re.fullmatch("[0-9a-f]{64}", digest):
            path = assets / filename(project_id, size, digest)
            if path.is_file():
                candidate = path.read_bytes()
                if hashlib.sha256(candidate).hexdigest() == digest:
                    data = candidate
        if data is None:
            data = encode(master, size)
            digest = hashlib.sha256(data).hexdigest()
        record[str(size)] = digest
        result[size] = ("assets/" + filename(project_id, size, digest), data)
    return result, record
