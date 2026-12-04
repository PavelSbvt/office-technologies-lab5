"""Аналитические запросы к базе данных фотоархива.

Модуль инкапсулирует SQL-запросы с группировкой, агрегированием и
сравнением показателей. Возвращает обычные Python-структуры (dict/list),
чтобы их можно было использовать и в графиках, и в отчёте.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class AlbumStats:
    """Сводная статистика по одному альбому."""

    album_id: int
    title: str
    photos_count: int
    avg_iso: float | None
    avg_aperture: float | None
    avg_focal_length: float | None
    cameras_used: int
    lenses_used: int


@dataclass
class ArchiveAnalytics:
    """Полный набор показателей, необходимых для отчёта."""

    total_albums: int
    total_photos: int
    total_cameras: int
    total_lenses: int
    album_stats: list[AlbumStats] = field(default_factory=list)
    photos_by_camera: list[tuple[str, int]] = field(default_factory=list)
    photos_by_month: list[tuple[str, int]] = field(default_factory=list)
    iso_distribution: list[tuple[str, int]] = field(default_factory=list)
    busiest_album: tuple[str, int] | None = None
    top_camera: tuple[str, int] | None = None


def _camera_label(row: sqlite3.Row) -> str:
    """Собирает читаемую подпись камеры из brand/model."""
    brand = (row["brand"] or "").strip()
    model = (row["model"] or "").strip()
    return f"{brand} {model}".strip() or "Неизвестная камера"


def collect_analytics(conn: sqlite3.Connection) -> ArchiveAnalytics:
    """Выполняет набор аналитических запросов и собирает ArchiveAnalytics.

    Используются:
    - COUNT/GROUP BY для подсчёта фото по камерам и месяцам;
    - AVG для средних параметров съёмки;
    - подзапросы для поиска «самого активного» альбома и камеры.

    :param conn: соединение с SQLite (row_factory=sqlite3.Row)
    :return: заполненная структура ArchiveAnalytics
    """
    total_albums = conn.execute("SELECT COUNT(*) AS c FROM albums").fetchone()["c"]
    total_photos = conn.execute("SELECT COUNT(*) AS c FROM photos").fetchone()["c"]
    total_cameras = conn.execute("SELECT COUNT(*) AS c FROM cameras").fetchone()["c"]
    total_lenses = conn.execute("SELECT COUNT(*) AS c FROM lenses").fetchone()["c"]

    # Статистика по альбомам: количество фото + средние параметры + число камер/объективов
    album_rows = conn.execute(
        """
        SELECT
            a.id            AS album_id,
            a.title         AS title,
            COUNT(p.id)     AS photos_count,
            AVG(p.iso)      AS avg_iso,
            AVG(p.aperture) AS avg_aperture,
            AVG(p.focal_length) AS avg_focal_length,
            COUNT(DISTINCT p.camera_id) AS cameras_used,
            COUNT(DISTINCT p.lens_id)   AS lenses_used
        FROM albums a
        LEFT JOIN photos p ON p.album_id = a.id
        GROUP BY a.id
        ORDER BY photos_count DESC
        """
    ).fetchall()

    album_stats = [
        AlbumStats(
            album_id=row["album_id"],
            title=row["title"],
            photos_count=row["photos_count"],
            avg_iso=row["avg_iso"],
            avg_aperture=row["avg_aperture"],
            avg_focal_length=row["avg_focal_length"],
            cameras_used=row["cameras_used"],
            lenses_used=row["lenses_used"],
        )
        for row in album_rows
    ]

    # Топ камер по числу фото
    camera_rows = conn.execute(
        """
        SELECT c.brand, c.model, COUNT(p.id) AS cnt
        FROM cameras c
        JOIN photos p ON p.camera_id = c.id
        GROUP BY c.id
        ORDER BY cnt DESC
        """
    ).fetchall()
    photos_by_camera = [(_camera_label(r), r["cnt"]) for r in camera_rows]

    # Распределение фото по месяцам съёмки (shot_at хранится как ISO-строка)
    month_rows = conn.execute(
        """
        SELECT substr(shot_at, 1, 7) AS month, COUNT(*) AS cnt
        FROM photos
        WHERE shot_at IS NOT NULL
        GROUP BY month
        ORDER BY month
        """
    ).fetchall()
    photos_by_month = [(r["month"], r["cnt"]) for r in month_rows]

    # Распределение по диапазонам ISO — это уже производный показатель
    iso_rows = conn.execute(
        """
        SELECT
            CASE
                WHEN iso IS NULL      THEN 'нет данных'
                WHEN iso < 400        THEN '< 400'
                WHEN iso < 800        THEN '400–799'
                WHEN iso < 1600       THEN '800–1599'
                WHEN iso < 3200       THEN '1600–3199'
                ELSE '≥ 3200'
            END AS iso_range,
            COUNT(*) AS cnt
        FROM photos
        GROUP BY iso_range
        ORDER BY cnt DESC
        """
    ).fetchall()
    iso_distribution = [(r["iso_range"], r["cnt"]) for r in iso_rows]

    busiest_album = (
        (album_stats[0].title, album_stats[0].photos_count) if album_stats else None
    )
    top_camera = photos_by_camera[0] if photos_by_camera else None

    return ArchiveAnalytics(
        total_albums=total_albums,
        total_photos=total_photos,
        total_cameras=total_cameras,
        total_lenses=total_lenses,
        album_stats=album_stats,
        photos_by_camera=photos_by_camera,
        photos_by_month=photos_by_month,
        iso_distribution=iso_distribution,
        busiest_album=busiest_album,
        top_camera=top_camera,
    )
