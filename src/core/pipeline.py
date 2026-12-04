"""Полный конвейер: импорт → анализ → графики → отчёт.

После изменения исходных данных достаточно вызвать run_pipeline(),
чтобы получить актуальный DOCX без ручной правки содержимого.
"""

from __future__ import annotations

from pathlib import Path

import core.database as db
from core.analistics import collect_analytics
from core.charts import build_all_charts
from core.image_processing import parse_exif
from core.models import Album, Photo

import hashlib


BASE_DIR = Path(__file__).resolve().parents[2]
"""Корень проекта (папка office-technologies-lab5)."""

DB_PATH = BASE_DIR / "photo_archive.sqlite3"
"""Путь к БД, не зависящий от текущей рабочей директории."""

OUTPUT_DIR = BASE_DIR / "output"
"""Куда складывать графики и отчёт."""


def file_hash(path: Path) -> str:
    """SHA-256 содержимого файла — используется для дедупликации фото."""
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            h.update(chunk)
    return h.hexdigest()


def import_album(conn, album_id: int, folder: Path) -> int:
    """Импортирует папку с фото в уже существующий альбом."""
    for path in folder.iterdir():
        if not path.is_file():
            continue
        meta = parse_exif(path)
        camera_id = db.get_or_create_camera(
            conn, meta.get("camera_brand", ""), meta.get("camera_model", "")
        )
        lens_id = db.get_or_create_lens(
            conn, meta.get("lens_brand", ""), meta.get("lens_model", "")
        )
        photo = Photo(
            album_id=album_id,
            file_path=path.resolve(),
            file_hash=file_hash(path),
            format=path.suffix.lower().lstrip("."),
            shot_at=meta.get("shot_at"),
            iso=meta.get("iso"),
            shutter=meta.get("shutter"),
            aperture=meta.get("aperture"),
            focal_length=meta.get("focal_length"),
            camera_id=camera_id,
            lens_id=lens_id,
        )
        db.insert_photo(conn, photo)
    return album_id


def run_pipeline(conn) -> Path:
    """Полный цикл: анализ → графики → DOCX."""
    analytics = collect_analytics(conn)
    charts = build_all_charts(analytics, OUTPUT_DIR / "charts")

    from core.report import build_report
    return build_report(analytics, charts, OUTPUT_DIR / "report.docx")
