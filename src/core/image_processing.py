from datetime import datetime
from fractions import Fraction
from pathlib import Path

from PIL import Image
from PIL.ExifTags import Base


SUPPORTED = {".jpg", ".jpeg", ".png", ".tif", ".tiff"}


def _to_float(value) -> float | None:
    """Безопасно приводит значение EXIF к float (для выдержки, диафрагмы и т.д.)."""
    if value is None:
        return None
    try:
        if isinstance(value, Fraction):
            return float(value)
        if isinstance(value, tuple):
            return float(value[0]) / float(value[1]) if value[1] else None
        return float(value)
    except (TypeError, ValueError, ZeroDivisionError):
        return None


def parse_exif(path: Path) -> dict:
    """Возвращает словарь с распарсенными полями или пустой dict при ошибке."""
    ext = path.suffix.lower()
    if ext not in SUPPORTED:
        return {}

    try:
        with Image.open(path) as img:
            raw = img.getexif()
            # Иногда основные данные лежат в под-IFD (Exif IFD)
            exif_ifd = raw.get_ifd(Base.ExifOffset) if Base.ExifOffset in raw else {}
    except Exception:
        return {}

    if not raw:
        return {}

    result = {}

    # --- Камера (Make / Model) ---
    make = str(raw.get(Base.Make, "")).strip()
    model = str(raw.get(Base.Model, "")).strip()
    if make or model:
        result["camera_brand"] = make
        result["camera_model"] = model

    # --- Объектив (LensMake / LensModel) ---
    lens_make = str(raw.get(Base.LensMake, "")).strip()
    lens_model = str(raw.get(Base.LensModel, "")).strip()
    if lens_make or lens_model:
        result["lens_brand"] = lens_make
        result["lens_model"] = lens_model

    # --- Дата съёмки ---
    # Иногда DateTimeOriginal лежит в основном словаре, иногда в Exif IFD
    dt_str = raw.get(Base.DateTimeOriginal) or exif_ifd.get(Base.DateTimeOriginal)
    if dt_str:
        try:
            # Формат обычно "YYYY:MM:DD HH:MM:SS"
            result["shot_at"] = datetime.strptime(str(dt_str), "%Y:%m:%d %H:%M:%S")
        except ValueError:
            pass

    # --- ISO ---
    iso = exif_ifd.get(Base.ISOSpeedRatings) or raw.get(Base.ISOSpeedRatings)
    if isinstance(iso, (list, tuple)):
        iso = iso[0] if iso else None
    if isinstance(iso, int):
        result["iso"] = iso

    # --- Выдержка ---
    et = exif_ifd.get(Base.ExposureTime) or raw.get(Base.ExposureTime)
    shutter = _to_float(et)
    if shutter is not None:
        result["shutter"] = shutter

    # --- Диафрагма ---
    fn = exif_ifd.get(Base.FNumber) or raw.get(Base.FNumber)
    aperture = _to_float(fn)
    if aperture is not None:
        result["aperture"] = aperture

    # --- Фокусное расстояние ---
    fl = exif_ifd.get(Base.FocalLength) or raw.get(Base.FocalLength)
    focal = _to_float(fl)
    if focal is not None:
        result["focal_length"] = focal

    return result
