from pathlib import Path

from PyQt6.QtCore import Qt, QEvent, QTimer, QThread, pyqtSignal
from PyQt6.QtGui import QCloseEvent
from PyQt6.QtWidgets import (
    QFileDialog,
    QMainWindow,
    QMessageBox)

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

    def run(self):
        """
        Функция запуска сбора информации с документов пользователя
        """
        Rich.debug_log("Инициализация запуска")
