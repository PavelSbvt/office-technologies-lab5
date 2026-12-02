from datetime import datetime
from fractions import Fraction
from pathlib import Path

from PIL import Image, ExifTags
from PIL.ExifTags import Base

SUPPORTED = {".jpg", ".jpeg", ".png", ".tif", ".tiff"}

# теги EXIF, которые нам нужны
TAGS = {
    "Make": Base.Make,
    "Model": Base.Model,
    "LensMake": Base.LensMake,
    "LensModel": Base.LensModel,
    "DateTimeOriginal": Base.DateTimeOriginal,
    "ISOSpeedRatings": Base.ISOSpeedRatings,
    "ExposureTime": Base.ExposureTime,
    "FNumber": Base.FNumber,
    "FocalLength": Base.FocalLength,
}


def parse_exif(path: Path) -> dict:
    """Возвращает словарь с распарсенными полями или пустой dict при ошибке."""
    ext = path.suffix.lower()
    if ext not in SUPPORTED:
        return {}  # NEF пока не поддерживаем — логируем и пропускаем

    try:
        with Image.open(path) as img:
            raw = img.getexif()
    except Exception:
        return {}

    if not raw:
        return {}

    def get(name):
        tag = TAGS[name]
        return raw.get(tag)

    result = {}

    # камера
    make = (get("Make") or "").strip()
    model = (get("Model") or "").strip()
    if make or model:
        result["camera_brand"] = make
        result["camera_model"] = model

    # объектив
    lens_make = (get("LensMake") or "").strip()
    lens_model = (get("LensModel") or "").strip()
    if lens_make or lens_model:
        result["lens_brand"] = lens_make
        result["lens_model"] = lens_model

    # дата
    dt_str = get("DateTimeOriginal")
    if dt_str:
        try:
            result["shot_at"] = datetime.strptime(str(dt_str), "%Y:%m:%d %H:%M:%S")
        except ValueError:
            pass

    # ISO
    iso = get("ISOSpeedRatings")
    if isinstance(iso, (list, tuple)):
        iso = iso[0] if iso else None
    if isinstance(iso, int):
        result["iso"] = iso

    # выдержка: Fraction или tuple
    et = get("ExposureTime")
    if et is not None:
        try:
            frac = et if isinstance(et, Fraction) else Fraction(*et) if isinstance(et, tuple) else Fraction(et)
            result["shutter"] = float(frac)
        except (TypeError, ValueError, ZeroDivisionError):
            pass

    # диафрагма
    fn = get("FNumber")
    if fn is not None:
        try:
            frac = fn if isinstance(fn, Fraction) else Fraction(*fn) if isinstance(fn, tuple) else Fraction(fn)
            result["aperture"] = float(frac)
        except (TypeError, ValueError, ZeroDivisionError):
            pass

    # фокусное расстояние
    fl = get("FocalLength")
    if fl is not None:
        try:
            frac = fl if isinstance(fl, Fraction) else Fraction(*fl) if isinstance(fl, tuple) else Fraction(fl)
            result["focal_length"] = float(frac)
        except (TypeError, ValueError, ZeroDivisionError):
            pass

    return result