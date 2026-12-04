"""Построение диаграмм по данным аналитики.

Каждая функция сохраняет PNG в указанную папку и возвращает путь к файлу,
чтобы его можно было вставить в DOCX.
"""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # headless-режим: без GUI, важно для скриптов и CI
import matplotlib.pyplot as plt

from core.analistics import ArchiveAnalytics


def _save(fig: plt.Figure, out_path: Path) -> Path:
    """Сохраняет фигуру в PNG и закрывает её, чтобы не копилась память."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(out_path, dpi=150)
    plt.close(fig)
    return out_path


def build_photos_by_camera_chart(
    analytics: ArchiveAnalytics, out_dir: Path
) -> Path | None:
    """Столбчатая диаграмма: количество фото по камерам.

    :return: путь к PNG или None, если данных нет
    """
    if not analytics.photos_by_camera:
        return None
    labels = [label for label, _ in analytics.photos_by_camera]
    values = [cnt for _, cnt in analytics.photos_by_camera]

    fig, ax = plt.subplots(figsize=(7, 4))
    ax.bar(range(len(labels)), values, color="#7FC74C")
    ax.set_xticks(range(len(labels)))
    ax.set_xticklabels(labels, rotation=30, ha="right", fontsize=9)
    ax.set_ylabel("Количество фото")
    ax.set_title("Фото по камерам")
    return _save(fig, out_dir / "chart_cameras.png")


def build_photos_by_month_chart(
    analytics: ArchiveAnalytics, out_dir: Path
) -> Path | None:
    """Линейный график: количество фото по месяцам съёмки."""
    if not analytics.photos_by_month:
        return None
    labels = [m for m, _ in analytics.photos_by_month]
    values = [c for _, c in analytics.photos_by_month]

    fig, ax = plt.subplots(figsize=(7, 4))
    ax.plot(labels, values, marker="o", color="#9BE15D")
    ax.set_ylabel("Количество фото")
    ax.set_title("Динамика съёмки по месяцам")
    ax.tick_params(axis="x", rotation=45, labelsize=9)
    return _save(fig, out_dir / "chart_months.png")


def build_iso_distribution_chart(
    analytics: ArchiveAnalytics, out_dir: Path
) -> Path | None:
    """Круговая диаграмма: распределение фото по диапазонам ISO."""
    if not analytics.iso_distribution:
        return None
    labels = [lbl for lbl, _ in analytics.iso_distribution]
    values = [c for _, c in analytics.iso_distribution]

    fig, ax = plt.subplots(figsize=(6, 5))
    ax.pie(values, labels=labels, autopct="%1.0f%%", startangle=90)
    ax.set_title("Распределение по ISO")
    return _save(fig, out_dir / "chart_iso.png")


def build_all_charts(analytics: ArchiveAnalytics, out_dir: Path) -> list[Path]:
    """Строит все доступные графики и возвращает список путей к PNG."""
    paths: list[Path] = []
    for builder in (
        build_photos_by_camera_chart,
        build_photos_by_month_chart,
        build_iso_distribution_chart,
    ):
        path = builder(analytics, out_dir)
        if path is not None:
            paths.append(path)
    return paths
