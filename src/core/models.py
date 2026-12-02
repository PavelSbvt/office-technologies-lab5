from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path


@dataclass
class Album:
    """Класс альбома для фотографий"""
    title: str
    note: str = ""
    rating: int = 0
    color_mark: str = ""
    created_at: datetime = field(default_factory=datetime.now)
    reminder_at: datetime | None = None
    id: int | None = None


@dataclass
class Photo:
    """класс для фотографии (одной)"""
    album_id: int
    file_path: Path
    file_hash: str
    format: str
    shot_at: datetime | None = None
    iso: int | None = None
    shutter: float | None = None  # выдержка в секундах
    aperture: float | None = None  # диафрагма
    focal_length: float | None = None  # мм
    camera_id: int | None = None
    lens_id: int | None = None
    id: int | None = None


@dataclass
class Camera:
    """Класс для камеры"""
    brand: str
    model: str
    id: int | None = None


@dataclass
class Lens:
    """Класс для объектива"""
    brand: str
    model: str
    id: int | None = None
