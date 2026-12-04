"""Генерация итогового DOCX-отчёта по данным фотоархива.

Модуль содержит как «статичные» части отчёта (заголовок, таблицы),
так и динамические фрагменты, выбираемые по значениям показателей
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from docx import Document
from docx.shared import Pt, Inches

from core.analistics import ArchiveAnalytics, AlbumStats


def _dynamic_summary(analytics: ArchiveAnalytics) -> str:
    """Динамический вывод по общему объёму архива (п.7).

    Выбирает один из трёх вариантов текста в зависимости от числа фото.
    """
    total = analytics.total_photos
    if total == 0:
        return "Архив пуст: фотографии ещё не добавлены. Рекомендуется импортировать альбом."
    if total < 10:
        return (
            f"В архиве пока {total} фото — этого достаточно для проверки работы системы, "
            "но для содержательной статистики рекомендуется добавить больше снимков."
        )
    if total < 100:
        return f"В архиве {total} фото — объём достаточен для базовой аналитики."
    return f"В архиве {total} фото — это крупная коллекция, статистика устойчива."


def _dynamic_camera_comment(analytics: ArchiveAnalytics) -> str:
    """Динамический комментарий про доминирующую камеру (п.7)."""
    if not analytics.top_camera:
        return "Камеры не определены: в метаданных фото отсутствует информация об устройстве."
    name, count = analytics.top_camera
    share = count / analytics.total_photos if analytics.total_photos else 0
    if share >= 0.5:
        return (
            f"Основная камера — {name}: на неё снято {share:.0%} всех фото. "
            "Остальные устройства используются эпизодически."
        )
    return (
        f"Камеры распределены равномерно; лидирует {name} с долей {share:.0%}. "
        "Явного доминирования одного устройства нет."
    )


def _dynamic_iso_comment(analytics: ArchiveAnalytics) -> str:
    """Динамический комментарий по условиям освещённости (п.7)."""
    high_iso = 0
    for label, count in analytics.iso_distribution:
        if label in {"1600–3199", "≥ 3200"}:
            high_iso += count
    if analytics.total_photos == 0:
        return "Нет данных для оценки условий освещённости."
    share = high_iso / analytics.total_photos
    if share >= 0.3:
        return (
            f"Значительная доля снимков ({share:.0%}) сделана на ISO 1600 и выше — "
            "съёмка часто велась в условиях недостаточного освещения."
        )
    return (
        f"Большинство снимков сделано при умеренном ISO: доля кадров на ISO ≥ 1600 "
        f"составляет {share:.0%}."
    )


def _dynamic_album_comment(stats: list[AlbumStats]) -> str:
    """Динамический вывод по альбомам (п.7)."""
    if not stats:
        return "Альбомы отсутствуют."
    empty = [s for s in stats if s.photos_count == 0]
    if empty:
        names = ", ".join(s.title for s in empty)
        return f"Есть пустые альбомы: {names}. Рекомендуется наполнить или удалить их."
    busiest = stats[0]
    return (
        f"Самый наполненный альбом — «{busiest.title}» ({busiest.photos_count} фото). "
        f"Средние параметры: ISO ≈ {busiest.avg_iso or 0:.0f}, "
        f"диафрагма ≈ f/{busiest.avg_aperture or 0:.1f}."
    )


def build_report(
    analytics: ArchiveAnalytics,
    chart_paths: list[Path],
    out_path: Path,
) -> Path:
    """Собирает итоговый DOCX-отчёт и сохраняет его.

    :param analytics: показатели, полученные из БД
    :param chart_paths: список путей к PNG-графикам
    :param out_path: куда сохранить DOCX
    :return: путь к сохранённому файлу
    """
    doc = Document()

    # Заголовок и основные сведения
    doc.add_heading("Отчёт по фотоархиву", level=0)
    doc.add_paragraph(
        f"Дата формирования: {datetime.now().strftime('%d.%m.%Y %H:%M')}"
    )
    doc.add_paragraph(
        f"Альбомов: {analytics.total_albums}; фотографий: {analytics.total_photos}; "
        f"камер: {analytics.total_cameras}; объективов: {analytics.total_lenses}."
    )

    # Ключевые показатели
    doc.add_heading("Ключевые показатели", level=1)
    doc.add_paragraph(_dynamic_summary(analytics))
    doc.add_paragraph(_dynamic_camera_comment(analytics))
    doc.add_paragraph(_dynamic_iso_comment(analytics))
    doc.add_paragraph(_dynamic_album_comment(analytics.album_stats))

    # Таблица по альбомам
    doc.add_heading("Статистика по альбомам", level=1)
    table = doc.add_table(rows=1, cols=6)
    table.style = "Light Grid Accent 1"
    headers = ["Альбом", "Фото", "Ср. ISO", "Ср. f/", "Ср. фокус, мм", "Камер"]
    for i, h in enumerate(headers):
        table.rows[0].cells[i].text = h
    for s in analytics.album_stats:
        row = table.add_row().cells
        row[0].text = s.title
        row[1].text = str(s.photos_count)
        row[2].text = f"{s.avg_iso:.0f}" if s.avg_iso is not None else "—"
        row[3].text = f"{s.avg_aperture:.1f}" if s.avg_aperture is not None else "—"
        row[4].text = f"{s.avg_focal_length:.0f}" if s.avg_focal_length is not None else "—"
        row[5].text = str(s.cameras_used)

    # Графики
    doc.add_heading("Визуализация", level=1)
    for path in chart_paths:
        doc.add_picture(str(path), width=Inches(6))
        doc.add_paragraph(path.stem)

    # Выводы
    doc.add_heading("Выводы", level=1)
    doc.add_paragraph(_dynamic_summary(analytics))

    out_path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(out_path)
    return out_path
