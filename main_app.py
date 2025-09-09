import sys
import os
import logging
from PyQt6.QtWidgets import QApplication, QStyleFactory
from PyQt6.QtCore import QCoreApplication, QSettings

try:
    from app_logic import ImpedancePlotterApp
    from styles import MODERN_STYLE_SHEET
except ImportError as e:
     print(f"КРИТИЧЕСКАЯ ОШИБКА импорта в main.py: {e}.", file=sys.stderr)
     sys.exit(f"Критическая ошибка импорта: {e}")

log = logging.getLogger(__name__)

def main():
    log_filename = 'impedance_plotter.log'
    logging.basicConfig(level=logging.INFO,
                        format='%(asctime)s [%(levelname)-7s] %(name)s: %(message)s',
                        filename=log_filename, filemode='w', encoding='utf-8')

    QCoreApplication.setApplicationName("ImpedancePlotter")

    app = QApplication(sys.argv)

    log.info("Попытка применить стиль Fusion.")
    available_styles = QStyleFactory.keys()
    if 'Fusion' in available_styles:
        try:
            app.setStyle('Fusion')
            log.info("Применен стиль Fusion.")
        except Exception as e_style:
            log.warning(f"Не удалось применить стиль Fusion: {e_style}")
    else:
        log.warning("Стиль Fusion не найден. Используется стиль по умолчанию.")

    try:
        current_stylesheet = app.styleSheet()
        app.setStyleSheet(current_stylesheet + MODERN_STYLE_SHEET)
        log.info("Применен пользовательский QSS.")
    except Exception as e_qss:
        log.warning(f"Не удалось применить пользовательский QSS: {e_qss}")

    add_console_logging = True
    if add_console_logging:
        log.info(f"Логирование также ведется в файл: {log_filename}")
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setLevel(logging.INFO)
        log_formatter = logging.Formatter('%(asctime)s [%(levelname)-7s] %(name)s: %(message)s')
        console_handler.setFormatter(log_formatter)
        logging.getLogger('').addHandler(console_handler)

    main_window = ImpedancePlotterApp()
    main_window.show()

    sys.exit(app.exec())

if __name__ == '__main__':
    main()