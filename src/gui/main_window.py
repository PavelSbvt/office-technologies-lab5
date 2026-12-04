from pathlib import Path
import sqlite3

from PyQt6.QtCore import Qt, QEvent, QTimer, QSize
from PyQt6.QtGui import QCloseEvent, QPixmap, QIcon
from PyQt6.QtWidgets import (
    QFileDialog,
    QMainWindow,
    QMessageBox,
    QListWidgetItem,
    QPushButton,
    QDialog,
    QVBoxLayout,
    QLabel,
)

import core.database as db
from core.models import Album
from utils.output_rich import Rich
from gui.ui.ui_main_window import Ui_MainWindow


USER_FILES_DIR = Path(__file__).resolve().parents[2] / "user_files"
"""Путь к папке с файлами пользователя"""


class MainWindow(QMainWindow):
    """
    Класс тестового окна воркера документов.

    Главная вкладка окна - "Главная" - содержит кнопки для выбора файлов и кнопку
    запуска сбора информации.

    Создано на PyQt6 с помощью Qt Designer собрана форма интерфейса, скомпилирована
    с помощью pyuic6
    """

    ui: Ui_MainWindow
    """Скомпилированный пайтон класс интерфейса из ui файла pyqt"""

    def __init__(self) -> None:
        """
        Создаёт главное окно, загружает интерфейс и подключает сигналы.
        """
        super().__init__()

        self.working_thread = None

        self.ui = Ui_MainWindow()
        self.ui.setupUi(self)

        # перетаскивание окна
        self.ui.main_back_widget.installEventFilter(self)

        self.ui.run_button.clicked.connect(self.run)
        self.ui.button_choose_files.clicked.connect(self.choose_folder)
        self._selected_folder: Path | None = None

        self.ui.button_create_album.clicked.connect(self.create_album)
        # self.ui.button_create_album.clicked.connect(self.import_into_album)
        self.ui.list_albums.currentItemChanged.connect(
            lambda current, _previous: self.on_album_selected(current) if current else None
        )

        self._current_album_id: int | None = None
        self.refresh_albums()

        # подключение стиля из qss
        base = Path(__file__).resolve().parent
        qss_path = base / "styles/standard-theme-style.qss"

        if qss_path.exists():
            with open(qss_path, "r", encoding="utf-8") as f:
                self.setStyleSheet(f.read())
        else:
            Rich.warning_log(f"QSS-файл не найден: {qss_path}")

        self.set_styles_for_buttons()

        self.base_position_gradient: float = 0.0
        self.direction_animation: int = 1
        self.speed: float = 0.02

        self.gradient_1_pos: float = 0.4
        self.gradient_2_pos: float = 0.7
        self.opacity_animation: float = 0.025

        self.change_color: int = 1
        self.change_color_direction: int = 1

        self.gradient_timer = QTimer(self)
        self.gradient_timer.timeout.connect(self.update_animation_gradient)
        self.gradient_timer.start(40)

    def eventFilter(self, obj, event) -> bool:
        """
        Функция для перемещения окна перетаскиванием за сожержимое
        """
        if (obj is self.ui.main_back_widget
                and event.type() == QEvent.Type.MouseButtonPress
                and event.button() == Qt.MouseButton.LeftButton):
            self.windowHandle().startSystemMove()
        return super().eventFilter(obj, event)

    def closeEvent(self, event: QCloseEvent) -> None:
        """
        Ловит событие закрытия окна и выводит лог о закрытии окна.

        :param event: событие закрытия окна
        """
        Rich.exit_log("Выход из приложения - закрытие главного окна")

        if hasattr(self, "gradient_timer"):
            self.gradient_timer.stop()
            Rich.debug_log("Таймер для гралиента остановлен")

    def choose_folder(self) -> None:
        """Открывает диалог выбора папки с фото и запоминает путь."""
        folder = QFileDialog.getExistingDirectory(self, "Выберите папку с фотографиями")
        if not folder:
            return
        self._selected_folder = Path(folder)
        self.ui.label_with_paths.setText(folder)
        Rich.success_log(f"Выбрана папка: {folder}")

    def run(self) -> None:
        """Запускает полный конвейер: анализ → графики → DOCX."""
        from core import pipeline

        conn = pipeline.db.connect(pipeline.DB_PATH)
        try:
            # Передаем только соединение с БД, импорт фото уже не нужен,
            # так как мы добавляем их через кнопку "Создать альбом"
            report_path = pipeline.run_pipeline(conn)
            Rich.success_log(f"Отчёт сформирован: {report_path}")
            QMessageBox.information(
                self, "Готово", f"Отчёт сохранён:\n{report_path}"
            )
        except Exception as exc:  # noqa: BLE001
            Rich.log_error("Ошибка при формировании отчёта", str(exc))
            QMessageBox.critical(self, "Ошибка", str(exc))
        finally:
            conn.close()

    def _album_from_form(self) -> Album:
        """Собирает объект Album из полей формы на главной вкладке.

        Это и есть «форма ввода» как источник данных №2: пользователь
        задаёт название, заметку, оценку и цветную маркировку.
        """
        title = self.ui.line_album_title.text().strip()
        if not title:
            raise ValueError("Название альбома не может быть пустым")
        return Album(
            title=title,
            note=self.ui.line_album_note.text().strip(),
            rating=self.ui.spin_album_rating.value(),
            color_mark=self.ui.line_album_color.text().strip(),
        )

    def create_album(self) -> None:
        """Создаёт альбом из данных формы и сразу импортирует выбранную папку.

        Сценарий: пользователь выбрал папку на главной вкладке, заполнил
        поля формы и нажал кнопку. Мы создаём альбом в БД и импортируем
        все фото из папки в этот альбом.
        """
        from core import pipeline

        conn = db.connect()
        try:
            album = self._album_from_form()
            album_id = db.insert_album(conn, album)

            if self._selected_folder and self._selected_folder.is_dir():
                pipeline.import_album(conn, album_id, self._selected_folder)
                Rich.success_log(
                    f"Альбом #{album_id} «{album.title}» создан, "
                    f"фото импортированы из {self._selected_folder}"
                )
            else:
                Rich.warning_log("Папка не выбрана — создан пустой альбом")

            # очистка формы
            self.ui.line_album_title.clear()
            self.ui.line_album_note.clear()
            self.ui.line_album_color.clear()
            self.ui.spin_album_rating.setValue(0)
            self.ui.label_with_paths.setText("Пока нет папки")
            self._selected_folder = None

            self.refresh_albums()
        except Exception as exc:
            Rich.log_error("Не удалось создать альбом", str(exc))
            QMessageBox.warning(self, "Ошибка", str(exc))
        finally:
            conn.close()

    def refresh_albums(self) -> None:
        """Перечитывает альбомы из БД и заполняет QListWidget."""
        self.ui.list_albums.clear()
        conn = db.connect()
        try:
            rows = conn.execute(
                "SELECT id, title, rating FROM albums ORDER BY created_at DESC"
            ).fetchall()
            for row in rows:
                item = QListWidgetItem(f"#{row['id']}  {row['title']}  (★ {row['rating']})")
                item.setData(Qt.ItemDataRole.UserRole, row["id"])
                self.ui.list_albums.addItem(item)
        finally:
            conn.close()

    def on_album_selected(self, item: QListWidgetItem) -> None:
        """Показывает миниатюры фото выбранного альбома в сетке."""
        album_id = item.data(Qt.ItemDataRole.UserRole)
        self._current_album_id = album_id
        self.ui.label_album_view_title.setText(item.text())
        self._render_album_photos(album_id)

    def _render_album_photos(self, album_id: int) -> None:
        # очистка сетки
        while self.ui.grid_photos.count():
            child = self.ui.grid_photos.takeAt(0)
            if child.widget():
                child.widget().deleteLater()

        conn = db.connect()
        try:
            rows = conn.execute(
                """
                SELECT p.id, p.file_path, p.format, p.shot_at, p.iso,
                       p.shutter, p.aperture, p.focal_length,
                       c.brand AS cam_brand, c.model AS cam_model,
                       l.brand AS lens_brand, l.model AS lens_model
                FROM photos p
                LEFT JOIN cameras c ON c.id = p.camera_id
                LEFT JOIN lenses  l ON l.id = p.lens_id
                WHERE p.album_id = ?
                ORDER BY p.id
                """,
                (album_id,),
            ).fetchall()
        finally:
            conn.close()

        Rich.debug_log(f"Альбом #{album_id}: найдено {len(rows)} фото")

        if not rows:
            self.ui.label_album_view_title.setText(
                f"{self.ui.label_album_view_title.text().split(' — ')[0]} — фото пока нет"
            )
            return

        for index, row in enumerate(rows):
            btn = QPushButton()
            btn.setObjectName("photo_thumb")
            btn.setFixedSize(140, 140)
            btn.setToolTip(row["file_path"])
            btn.clicked.connect(
                lambda _=False, data=dict(row): self.show_photo_metadata(data)
            )

            BASE_DIR = Path(__file__).resolve().parents[2]  # корень проекта

            raw_path = Path(row["file_path"])
            if not raw_path.is_absolute():
                raw_path = BASE_DIR / raw_path

            pix = QPixmap(str(raw_path))
            if pix.isNull():
                # файл не найден — это и есть причина «пустых» кнопок
                Rich.warning_log(f"Не удалось загрузить: {row['file_path']}")
                btn.setText(row["file_path"].split("/")[-1][:18])
            else:
                btn.setIcon(QIcon(pix))
                btn.setIconSize(QSize(130, 130))

            self.ui.grid_photos.addWidget(btn, index // 4, index % 4)

    def show_photo_metadata(self, data: dict) -> None:
        """Открывает диалог с метаданными фото."""
        lines = [
            f"Файл: {data['file_path']}",
            f"Формат: {data['format']}",
            f"Дата съёмки: {data['shot_at'] or '—'}",
            f"ISO: {data['iso'] if data['iso'] is not None else '—'}",
            f"Выдержка: {data['shutter'] if data['shutter'] is not None else '—'} с",
            f"Диафрагма: f/{data['aperture']}" if data['aperture'] else "Диафрагма: —",
            f"Фокусное: {data['focal_length']} мм" if data['focal_length'] else "Фокусное: —",
            f"Камера: {(data['cam_brand'] or '')} {(data['cam_model'] or '')}".strip() or "Камера: —",
            f"Объектив: {(data['lens_brand'] or '')} {(data['lens_model'] or '')}".strip() or "Объектив: —",
        ]
        dialog = QDialog(self)
        dialog.setWindowTitle("Метаданные фото")
        layout = QVBoxLayout(dialog)
        for line in lines:
            layout.addWidget(QLabel(line))
        dialog.resize(520, 320)
        dialog.exec()

    def import_into_album(self) -> None:
        """Импортирует выбранную папку в текущий альбом.

        Если альбом не выбран — сначала создаёт его по форме.
        """
        if self._current_album_id is None:
            QMessageBox.information(self, "Альбом", "Сначала выберите или создайте альбом.")
            return
        folder = QFileDialog.getExistingDirectory(self, "Папка с фотографиями")
        if not folder:
            return
        from core import pipeline

        conn = db.connect()
        try:
            pipeline.import_album(conn, f"import_{self._current_album_id}", Path(folder))
            Rich.success_log(f"Импортирована папка {folder} в альбом #{self._current_album_id}")
            self._render_album_photos(self._current_album_id)
        except Exception as exc:
            Rich.log_error("Ошибка импорта", str(exc))
            QMessageBox.critical(self, "Ошибка", str(exc))
        finally:
            conn.close()

    def update_animation_gradient(self) -> None:
        """
        Анимация градиента: плавное смещение блика по виджету туда-обратно
        и периодическое изменение яркости его цвета.

        :return: None
        """

        r, g, b = 124, 252, 0

        # Смещение позиции градиента: движение и разворот на границах
        self.base_position_gradient += self.speed * self.direction_animation

        if self.base_position_gradient >= 0.7:
            self.base_position_gradient = 0.7
            self.direction_animation = -1

        elif self.base_position_gradient <= 0.0:
            self.base_position_gradient = 0.0
            self.direction_animation = 1

        pos = self.base_position_gradient

        self.change_color += 0.5 * self.change_color_direction

        if self.change_color >= 40:
            self.change_color = 40
            self.change_color_direction = -1
        elif self.change_color <= 1:
            self.change_color = 1
            self.change_color_direction = 1

        index_changed_color = int(self.change_color * 0.5)

        change_red = min(255, r + index_changed_color)
        change_green = min(255, g + index_changed_color)
        change_blue = min(255, b + index_changed_color)

        self.ui.main_back_widget.setStyleSheet(f"""
            QWidget#main_back_widget {{
                background: qlineargradient(
                    x1: 0.75, y1: 1, x2: 0.25, y2: 0.2,
                    stop: 0 rgba({r}, {g}, {b}, 0.0),
                    stop: {self.gradient_1_pos + pos * 0.3} rgba({r}, {g}, {b},
                    {self.opacity_animation:.2f}),
                    stop: {self.gradient_2_pos + pos * 0.3} rgba({change_red * 0.5:.0f},
                    {change_green * 0.5:.0f}, {change_blue * 0.5:.0f},
                    {self.opacity_animation:.2f}),
                    stop: 1 rgba({change_red}, {change_green}, {change_blue},
                    {self.opacity_animation * 4:.2f})
                );
                border-radius: 10px;
            }}
        """)

    def set_styles_for_buttons(self):
        """
        Функция для установки стилей и изображения на фон
        для кнопок запуска и остановки процесса
        """
        self.stop_button_path = Path("resources/icons/stop-button.png")
        self.run_button_path = Path("resources/icons/run-button.png")

        self.ui.run_button.setStyleSheet(f"""
                           QPushButton {{
                               background-image: url({self.run_button_path.as_posix()});
                               background-repeat: no-repeat;
                               background-position: center;
                               border: none;
                               background-color: transparent;
                               border-radius: 5px;
                           }}
                           QPushButton:hover {{
                               background-color: rgba(255, 255, 255, 0.08);
                           }}
                           QPushButton:pressed {{
                               background-color: rgba(255, 255, 255, 0.15);
                           }}
                       """)

        self.ui.stop_button.setStyleSheet(f"""
                    QPushButton {{
                        background-image: url({self.stop_button_path.as_posix()});
                        background-repeat: no-repeat;
                        background-position: center;
                        border: none;
                        background-color: #8A3535;
                        border-radius: 5px;
                    }}
                    QPushButton:hover {{
                        background-color: #B44747;
                    }}
                    QPushButton:pressed {{
                        background-color: #7A2E2E;
                    }}
                """)

        self.ui.stop_button.setVisible(False)
