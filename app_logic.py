# app_logic.py
import sys
import os
import logging
import numpy as np
import pandas as pd
from time import perf_counter
import json

import matplotlib.pyplot as plt
from matplotlib.colors import Normalize, to_rgba_array
from matplotlib import colormaps as mpl_colormaps

from PyQt6.QtWidgets import QMainWindow, QFileDialog, QMessageBox, QStyle, QToolTip, QApplication
from PyQt6.QtCore import QThread, pyqtSlot, QCoreApplication, QSettings, QStandardPaths, Qt, QPoint
from PyQt6.QtGui import QPalette, QColor, QAction, QCursor # Added QPoint, QCursor for tooltip

try:
    from ui_setup import Ui_MainWindow, DEFAULT_PARAMS # DEFAULT_PARAMS is used here
    from data_processing import DataProcessor
    from plotting_worker import PlottingWorker
    from comparison_processor import ComparisonProcessor
except ImportError as e:
    print(f"КРИТИЧЕСКАЯ ОШИБКА импорта в app_logic: {e}. Убедитесь, что все .py файлы находятся в одном каталоге.", file=sys.stderr)
    sys.exit(f"Критическая ошибка импорта: {e}")

log = logging.getLogger(__name__)

SETTINGS_GEOMETRY = "window/geometry"
SETTINGS_STATE = "window/state"
SETTINGS_LAST_DIR = "paths/last_csv_dir"
SETTINGS_LAST_SETTINGS_DIR = "paths/last_settings_dir"
PARAMS_PROCESSING = "processing_parameters"
PARAMS_PLOT = "plot_parameters"

DISTINCT_EDGE_COLORS = [
    '#FF0000', '#0000FF', '#00FF00', '#FF00FF', '#00FFFF',
    '#FFA500', '#A020F0', '#FFC0CB', '#40E0D0', '#FFFF00',
]


class ImpedancePlotterApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.ui = Ui_MainWindow()
        self.ui.setupUi(self)
        self.setWindowTitle("Impedance 3D Plotter")

        self.datasets = []
        self.current_filepaths = []
        self.current_plots_data = [] 
        self.comparison_results = None 

        self.cbar = None
        self.plotting_thread = None
        self.plotting_worker = None
        self.data_processor = DataProcessor()
        self.comparison_processor = ComparisonProcessor()

        self.surface_map = {}

        self._connect_signals()
        self._set_controls_enabled(False) 
        self.ui.load_button.setEnabled(True) 
        self.update_status("Готово. Загрузите CSV файл(ы) или настройки.")
        self._load_window_settings()

        if hasattr(self.ui, 'canvas') and self.ui.canvas:
            self.ui.canvas.mpl_connect('motion_notify_event', self._on_hover_3d)
        else:
            log.error("Не удалось подключить обработчик hover: self.ui.canvas не найден.")

        QCoreApplication.processEvents()
        initial_splitter_sizes = [max(250, int(self.width() * 0.30)), int(self.width() * 0.70)]
        settings = QSettings()
        if self.width() > 500 :
            try:
                current_sizes = self.ui.splitter.sizes()
                if not settings.value(SETTINGS_GEOMETRY) or sum(current_sizes) < self.ui.splitter.width() * 0.9:
                    self.ui.splitter.setSizes(initial_splitter_sizes)
                elif abs(current_sizes[0] / (current_sizes[0] + current_sizes[1]) - initial_splitter_sizes[0] / sum(initial_splitter_sizes)) > 0.1:
                    if not settings.value(SETTINGS_GEOMETRY):
                        self.ui.splitter.setSizes(initial_splitter_sizes)
            except Exception as e_split:
                log.warning(f"Не удалось установить начальные размеры сплиттера: {e_split}")

    def _connect_signals(self):
        self.ui.load_button.clicked.connect(self._load_csv_files)
        self.ui.plot_button.clicked.connect(self._start_plotting)
        self.ui.save_plot_button.clicked.connect(self._save_plot)
        
        # MODIFIED: Connect new reset button and remove old ones
        if hasattr(self.ui, 'reset_all_params_button'):
            self.ui.reset_all_params_button.clicked.connect(self._reset_all_parameters) # MODIFIED
            log.info("Сигнал для reset_all_params_button подключен.")
        else:
            log.warning("Кнопка 'reset_all_params_button' не найдена в UI. Кнопки сброса могут не работать.")
            # Fallback for old buttons (can be removed if ui_setup.py is guaranteed to be the new version)
            if hasattr(self.ui, 'reset_processing_button') and hasattr(self, '_reset_processing_params_legacy'):
                 self.ui.reset_processing_button.clicked.connect(self._reset_processing_params_legacy)
                 log.info("Подключена LEGACY кнопка reset_processing_button.")
            if hasattr(self.ui, 'reset_plot_button') and hasattr(self, '_reset_plot_params_legacy'):
                 self.ui.reset_plot_button.clicked.connect(self._reset_plot_params_legacy)
                 log.info("Подключена LEGACY кнопка reset_plot_button.")


        self.ui.actionSaveSettings.triggered.connect(self._save_app_settings_dialog)
        self.ui.actionLoadSettings.triggered.connect(self._load_app_settings_dialog)
        self.ui.actionExit.triggered.connect(self.close)

        if hasattr(self.ui, 'compare_button'):
            self.ui.compare_button.clicked.connect(self._perform_comparison)
            log.info("Сигнал для compare_button подключен.")
        else:
            log.warning("Кнопка 'compare_button' не найдена в UI. Функционал сравнения может быть недоступен.")

        if hasattr(self.ui, 'plot_abs_diff_button'):
            self.ui.plot_abs_diff_button.clicked.connect(lambda: self._plot_difference_surface(plot_type='absolute'))
            log.info("Сигнал для plot_abs_diff_button подключен.")
        else:
            log.warning("Кнопка 'plot_abs_diff_button' не найдена в UI.")

        if hasattr(self.ui, 'plot_perc_diff_button'):
            self.ui.plot_perc_diff_button.clicked.connect(lambda: self._plot_difference_surface(plot_type='percentage'))
            log.info("Сигнал для plot_perc_diff_button подключен.")
        else:
            log.warning("Кнопка 'plot_perc_diff_button' не найдена в UI.")


    def _set_controls_enabled(self, enabled_for_data_processing):
        has_data = bool(self.datasets)
        plot_exists = bool(self.current_plots_data and any(p is not None for p in self.current_plots_data))

        self.ui.x_combo.setEnabled(has_data and enabled_for_data_processing)
        self.ui.y_combo.setEnabled(has_data and enabled_for_data_processing)
        self.ui.real_z_combo.setEnabled(has_data and enabled_for_data_processing)
        self.ui.imag_z_combo.setEnabled(has_data and enabled_for_data_processing)
        self.ui.grid_res_spinbox.setEnabled(has_data and enabled_for_data_processing)
        self.ui.outlier_k_spinbox.setEnabled(has_data and enabled_for_data_processing)
        self.ui.outlier_std_spinbox.setEnabled(has_data and enabled_for_data_processing)
        self.ui.smoothing_sigma_spinbox.setEnabled(has_data and enabled_for_data_processing)
        
        self.ui.cmap_combo.setEnabled(has_data and enabled_for_data_processing)
        self.ui.plot_stride_spinbox.setEnabled(has_data and enabled_for_data_processing)

        # MODIFIED: Set enabled state for the new reset button and remove old ones
        if hasattr(self.ui, 'reset_all_params_button'):
            self.ui.reset_all_params_button.setEnabled(has_data and enabled_for_data_processing) # MODIFIED
        else: # Fallback for old buttons
            if hasattr(self.ui, 'reset_processing_button'): # Old button
                self.ui.reset_processing_button.setEnabled(has_data and enabled_for_data_processing)
            if hasattr(self.ui, 'reset_plot_button'): # Old button
                self.ui.reset_plot_button.setEnabled(has_data and enabled_for_data_processing)


        self.ui.plot_button.setEnabled(has_data and enabled_for_data_processing)
        
        can_initiate_compare = plot_exists and len(self.current_plots_data) >= 2 and \
                               all(self.current_plots_data[i] is not None for i in range(min(2, len(self.current_plots_data))))
        
        if hasattr(self.ui, 'compare_button'):
            self.ui.compare_button.setEnabled(can_initiate_compare and enabled_for_data_processing)
        
        comparison_was_successful = bool(self.comparison_results and self.comparison_results.get('error') is None)

        if hasattr(self.ui, 'plot_abs_diff_button'):
            self.ui.plot_abs_diff_button.setEnabled(comparison_was_successful and enabled_for_data_processing)
        if hasattr(self.ui, 'plot_perc_diff_button'):
            self.ui.plot_perc_diff_button.setEnabled(comparison_was_successful and enabled_for_data_processing)
        
        self.ui.save_plot_button.setEnabled(plot_exists or comparison_was_successful)


    @pyqtSlot(int, str)
    def update_progress(self, value, text):
        if not self.ui.progressBar.isVisible():
            self.ui.progressBar.setVisible(True)
        self.ui.progressBar.setValue(value)
        self.ui.progressBar.setFormat(f"{text} (%p%)")
        status_text = text[:100] + ("..." if len(text)>100 else "")
        try: self.ui.statusLabel.setText(status_text)
        except AttributeError: log.error("Не найден statusLabel в UI.")

    @pyqtSlot(str)
    def update_status(self, message):
        log.info(message)
        status_text = message[:100] + ("..." if len(message)>100 else "")
        try: self.ui.statusLabel.setText(status_text)
        except AttributeError: log.error("Не найден statusLabel в UI.")
        if not (self.plotting_thread and self.plotting_thread.isRunning()):
            self.ui.progressBar.setVisible(False)

    # MODIFIED: New single reset method combining old logic
    def _reset_all_parameters(self):
        # Reset processing parameters
        self.ui.grid_res_spinbox.setValue(DEFAULT_PARAMS['grid_res'])
        self.ui.outlier_k_spinbox.setValue(DEFAULT_PARAMS['outlier_k'])
        self.ui.outlier_std_spinbox.setValue(DEFAULT_PARAMS['outlier_std'])
        self.ui.smoothing_sigma_spinbox.setValue(DEFAULT_PARAMS['smoothing_sigma'])
        
        # Reset plot parameters
        default_cmap = DEFAULT_PARAMS['cmap']
        if self.ui.cmap_combo.findText(default_cmap) >= 0:
            self.ui.cmap_combo.setCurrentText(default_cmap)
        elif self.ui.cmap_combo.count() > 0:
            self.ui.cmap_combo.setCurrentIndex(0)
        self.ui.plot_stride_spinbox.setValue(DEFAULT_PARAMS['plot_stride'])
        
        self.update_status("Все параметры сброшены к значениям по умолчанию.")

    # MODIFIED: Kept old methods as "_legacy" for potential fallback during transition.
    # These can be removed if ui_setup.py is guaranteed to be the new version.
    def _reset_processing_params_legacy(self): # Old method, now with _legacy suffix
        self.ui.grid_res_spinbox.setValue(DEFAULT_PARAMS['grid_res'])
        self.ui.outlier_k_spinbox.setValue(DEFAULT_PARAMS['outlier_k'])
        self.ui.outlier_std_spinbox.setValue(DEFAULT_PARAMS['outlier_std'])
        self.ui.smoothing_sigma_spinbox.setValue(DEFAULT_PARAMS['smoothing_sigma'])
        self.update_status("Параметры обработки сброшены к значениям по умолчанию (legacy).")

    def _reset_plot_params_legacy(self): # Old method, now with _legacy suffix
        default_cmap = DEFAULT_PARAMS['cmap']
        if self.ui.cmap_combo.findText(default_cmap) >= 0:
            self.ui.cmap_combo.setCurrentText(default_cmap)
        elif self.ui.cmap_combo.count() > 0:
            self.ui.cmap_combo.setCurrentIndex(0)
        self.ui.plot_stride_spinbox.setValue(DEFAULT_PARAMS['plot_stride'])
        self.update_status("Параметры отображения графика сброшены к значениям по умолчанию (legacy).")
    # End of MODIFIED legacy methods

    def _load_csv_files(self):
        settings = QSettings()
        start_dir = settings.value(SETTINGS_LAST_DIR, QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DocumentsLocation))
        start_dir = start_dir if os.path.isdir(start_dir) else QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DocumentsLocation)

        filepaths, _ = QFileDialog.getOpenFileNames(self, "Выбрать CSV файл(ы)", start_dir, "CSV Files (*.csv);;All Files (*)")

        if not filepaths:
            return

        self.datasets = []
        self.current_filepaths = []
        self.current_plots_data = [] 
        self.comparison_results = None 
        loaded_successfully_count = 0
        first_file_columns = None
        error_files = []

        for filepath in filepaths:
            try:
                data = self.data_processor.load_data(filepath) 
                self.datasets.append(data)
                self.current_filepaths.append(filepath)
                loaded_successfully_count += 1
                if first_file_columns is None:
                    first_file_columns = data.columns.tolist()
                log.info(f"Файл '{os.path.basename(filepath)}' успешно загружен.")
            except Exception as e:
                log.exception(f"Ошибка загрузки файла {filepath}")
                error_files.append(os.path.basename(filepath))

        if error_files:
            QMessageBox.warning(self, "Ошибки загрузки", f"Не удалось загрузить следующие файлы:\n{', '.join(error_files)}")

        if not self.datasets:
            self.ui.file_label.setText("Файл(ы): Ошибка загрузки")
            self._clear_plot()
            self._set_controls_enabled(False) 
            self.ui.load_button.setEnabled(True) 
            self.update_status("Ни один файл не был загружен.")
            return

        if loaded_successfully_count > 0:
            if len(self.current_filepaths) == 1:
                self.ui.file_label.setText(f"Файл: {os.path.basename(self.current_filepaths[0])}")
            else:
                self.ui.file_label.setText(f"Загружено файлов: {loaded_successfully_count} (из {len(filepaths)})")

            settings.setValue(SETTINGS_LAST_DIR, os.path.dirname(self.current_filepaths[0]))

            if first_file_columns:
                combos = [self.ui.x_combo, self.ui.y_combo, self.ui.real_z_combo, self.ui.imag_z_combo]
                for combo in combos:
                    current_selection = combo.currentText()
                    combo.clear()
                    combo.addItems([""] + first_file_columns)
                    if current_selection in first_file_columns:
                        combo.setCurrentText(current_selection)
                    elif combo.count() > 0 : 
                        combo.setCurrentIndex(0)
                self._guess_columns(first_file_columns)

            self._clear_plot() 
            self._set_controls_enabled(True)
            self.update_status(f"Загружено файлов: {loaded_successfully_count}. Выберите колонки и параметры.")


    def _clear_plot(self):
        self.surface_map.clear()
        if hasattr(self.ui, 'ax') and self.ui.ax:
            self.ui.ax.cla()
            if self.cbar:
                try: self.cbar.remove()
                except Exception: pass
                self.cbar = None
            self.ui.ax.set_xlabel("X")
            self.ui.ax.set_ylabel("Y")
            self.ui.ax.set_zlabel("Z")
            self.ui.ax.set_title("")
            self.ui.canvas.draw_idle()
        self._set_controls_enabled(bool(self.datasets))


    def _guess_columns(self, columns):
        col_map = {
            self.ui.x_combo: ['Frequency', 'Freq', 'Частота', 'Hz', 'frequency', 'f'],
            self.ui.y_combo: ['Magnetic field', 'Field', 'Magnet', 'Поле', 'Oe', 'magnetic field', 'h', 'b'],
            self.ui.real_z_combo: ['Real Impedance', 'ReZ', 'Real', 'Real Part', 'real', 'rez', "r", 'z\'', 'Imp. (Ohm)'],
            self.ui.imag_z_combo: ['Imaginary Impedance', 'ImZ', 'Imaginary', 'Imag Part', 'imaginary', 'imz', "x", "im", 'z\"']
        }
        lower_cols = {c.lower(): c for c in columns}
        for combo, possible_names in col_map.items():
            if combo.currentIndex() > 0 and combo.currentText() in columns: 
                continue
            found = False
            for name in possible_names:
                if name.lower() in lower_cols:
                    combo.setCurrentText(lower_cols[name.lower()])
                    found = True
                    break
            if not found and combo.count() > 0 and combo.currentIndex() == 0: 
                pass


    @pyqtSlot()
    def _nullify_thread_worker_references(self):
        emitting_thread = self.sender()
        log.info(f"QThread ({emitting_thread}) has finished. Nullifying app's references.")
        if isinstance(emitting_thread, QThread):
            try:
                emitting_thread.finished.disconnect(self._nullify_thread_worker_references)
            except TypeError:
                log.debug(f"Could not disconnect _nullify_thread_worker_references from {emitting_thread}, possibly already disconnected.")
        if self.plotting_thread is emitting_thread:
            self.plotting_thread = None
            self.plotting_worker = None
            log.info("Application references to plotting_thread and plotting_worker have been nullified.")
        elif self.plotting_thread is None:
            log.info("self.plotting_thread was already None. No action taken for this specific emitting_thread.")
        else:
            log.warning(f"Received 'finished' from an old thread ({emitting_thread}), but self.plotting_thread points to a different thread ({self.plotting_thread}). References not nullified based on this signal.")


    def _start_plotting(self):
        if not self.datasets:
            QMessageBox.warning(self, "Нет данных", "Сначала загрузите CSV файл(ы)."); return

        if self.plotting_thread and self.plotting_thread.isRunning():
            QMessageBox.warning(self, "Выполнение", "Построение графика уже выполняется."); return
        
        self.current_plots_data = [] 
        self.comparison_results = None 

        try:
            common_params = {
                'x_col': self.ui.x_combo.currentText(),
                'y_col': self.ui.y_combo.currentText(),
                'real_z_col': self.ui.real_z_combo.currentText(),
                'imag_z_col': self.ui.imag_z_combo.currentText(),
                'grid_res': self.ui.grid_res_spinbox.value(),
                'k_neighbors': self.ui.outlier_k_spinbox.value(),
                'outlier_std': self.ui.outlier_std_spinbox.value(),
                'smooth_sigma': self.ui.smoothing_sigma_spinbox.value(),
                'cmap': self.ui.cmap_combo.currentText(),
                'plot_stride': self.ui.plot_stride_spinbox.value(),
            }

            x_col_val = common_params.get('x_col')
            y_col_val = common_params.get('y_col')
            real_z_col_val = common_params.get('real_z_col')
            imag_z_col_val = common_params.get('imag_z_col')

            if not (x_col_val and y_col_val): 
                QMessageBox.warning(self, "Ошибка выбора колонок", "Необходимо выбрать колонки для X и Y.")
                return

            plot_type_determined = None
            if real_z_col_val and imag_z_col_val:
                plot_type_determined = "magnitude"
                log.info("Обе колонки Re(Z) и Im(Z) выбраны. Будет построен график |Z|.")
            elif real_z_col_val:
                plot_type_determined = "real"
                log.info("Выбрана только колонка Re(Z). Будет построен график Re(Z).")
            elif imag_z_col_val:
                plot_type_determined = "imaginary"
                log.info("Выбрана только колонка Im(Z). Будет построен график Im(Z).")
            else:
                QMessageBox.warning(self, "Ошибка выбора колонок Z",
                                    "Необходимо выбрать колонку для Re(Z), ИЛИ для Im(Z), ИЛИ обе для построения графика |Z|.")
                return
            common_params['plot_type'] = plot_type_determined
            
            if common_params['x_col'] == common_params['y_col']:
                QMessageBox.warning(self, "Ошибка выбора колонок", "Колонки для X и Y должны быть разными."); return

            jobs_to_process = []
            for i, df_original in enumerate(self.datasets):
                df = df_original.copy() 
                job_specific_params = common_params.copy()
                job_specific_params['filename'] = os.path.basename(self.current_filepaths[i])

                missing_cols_current_df = []
                if job_specific_params['x_col'] and job_specific_params['x_col'] not in df.columns:
                    missing_cols_current_df.append(job_specific_params['x_col'])
                if job_specific_params['y_col'] and job_specific_params['y_col'] not in df.columns:
                    missing_cols_current_df.append(job_specific_params['y_col'])

                current_plot_type = job_specific_params['plot_type']
                if current_plot_type == "magnitude":
                    if job_specific_params.get('real_z_col') and job_specific_params['real_z_col'] not in df.columns:
                        missing_cols_current_df.append(job_specific_params['real_z_col'])
                    if job_specific_params.get('imag_z_col') and job_specific_params['imag_z_col'] not in df.columns:
                        missing_cols_current_df.append(job_specific_params['imag_z_col'])
                elif current_plot_type == "real":
                    if job_specific_params.get('real_z_col') and job_specific_params['real_z_col'] not in df.columns:
                        missing_cols_current_df.append(job_specific_params['real_z_col'])
                elif current_plot_type == "imaginary":
                    if job_specific_params.get('imag_z_col') and job_specific_params['imag_z_col'] not in df.columns:
                        missing_cols_current_df.append(job_specific_params['imag_z_col'])
                
                if missing_cols_current_df:
                    log.warning(f"Пропуск файла '{job_specific_params['filename']}', отсутствуют колонки: {', '.join(missing_cols_current_df)}")
                    QMessageBox.warning(self, "Пропуск файла", f"Файл '{job_specific_params['filename']}' будет пропущен, т.к. в нем отсутствуют выбранные колонки: {', '.join(missing_cols_current_df)}")
                    continue 

                jobs_to_process.append({
                    'data_df': df, 
                    'params': job_specific_params
                })

            if not jobs_to_process:
                QMessageBox.information(self, "Нет данных для обработки", "Все выбранные файлы были пропущены из-за отсутствия необходимых колонок или других ошибок.")
                self._restore_ui_after_plotting(success=False, message="Нет данных для обработки.")
                return

        except Exception as e:
            log.exception("Ошибка получения параметров для построения")
            QMessageBox.critical(self, "Ошибка параметров", f"Некорректные значения параметров:\n{e}"); return

        self._set_controls_enabled(False); self.ui.load_button.setEnabled(False)
        self.ui.plot_button.setText(" Обработка..."); self.ui.progressBar.setValue(0)
        self.ui.progressBar.setFormat("Запуск... (%p%)"); self.ui.progressBar.setVisible(True)

        self.plotting_worker = PlottingWorker(self.data_processor, jobs_to_process)
        self.plotting_thread = QThread()
        self.plotting_worker.moveToThread(self.plotting_thread)

        self.plotting_worker.finished.connect(
            lambda results: self._on_plotting_finished(results, is_difference_plot=False)
        )
        self.plotting_worker.error.connect(self._on_plotting_error)
        self.plotting_worker.progress.connect(self.update_progress)

        self.plotting_thread.started.connect(self.plotting_worker.run)
        self.plotting_worker.finished.connect(self.plotting_thread.quit)
        self.plotting_worker.finished.connect(self.plotting_worker.deleteLater)
        self.plotting_thread.finished.connect(self.plotting_thread.deleteLater)
        self.plotting_thread.finished.connect(self._nullify_thread_worker_references)

        self.plotting_thread.start()

    @pyqtSlot(object, bool) 
    def _on_plotting_finished(self, results_list_or_error, is_difference_plot=False):
        if isinstance(results_list_or_error, str): 
            self._on_plotting_error(results_list_or_error)
            return

        results_list = results_list_or_error 
        if not is_difference_plot: 
            self.current_plots_data = results_list 
        
        self.update_progress(100, "Отрисовка 3D графика(ов)...")
        log.info(f"Получены результаты. Это {'разностный' if is_difference_plot else 'оригинальный'} график.")
        
        self.surface_map.clear() 

        if not hasattr(self.ui, 'ax') or not self.ui.ax: 
            log.error("Оси (ax) не найдены в UI.")
            self._restore_ui_after_plotting(success=False, message="Ошибка UI: Графическая область не найдена.")
            return

        if not results_list or not any(r is not None for r in results_list):
            log.warning("Список результатов пуст или все результаты None.")
            self._restore_ui_after_plotting(success=False, message="Нет данных для отображения.")
            QMessageBox.information(self, "Нет данных", "Не удалось получить данные для построения графиков.")
            return
        
        valid_results_list = [r for r in results_list if r is not None and 'zi_smoothed' in r and r['zi_smoothed'] is not None]
        if not valid_results_list:
            log.warning("Все результаты были None или не содержали 'zi_smoothed'.")
            self._restore_ui_after_plotting(success=False, message="Нет данных для отображения после обработки.")
            QMessageBox.information(self, "Нет данных", "После обработки не найдено данных для построения.")
            return

        try:
            self.ui.ax.cla() 

            global_z_min_finite = float('inf')
            global_z_max_finite = float('-inf')
            
            for single_result in valid_results_list:
                zi_smoothed = single_result.get('zi_smoothed')
                if zi_smoothed is not None and np.any(np.isfinite(zi_smoothed)):
                    current_min = np.nanmin(zi_smoothed[np.isfinite(zi_smoothed)])
                    current_max = np.nanmax(zi_smoothed[np.isfinite(zi_smoothed)])
                    if np.isfinite(current_min): global_z_min_finite = min(global_z_min_finite, current_min)
                    if np.isfinite(current_max): global_z_max_finite = max(global_z_max_finite, current_max)
            
            if not (np.isfinite(global_z_min_finite) and np.isfinite(global_z_max_finite) and global_z_max_finite >= global_z_min_finite):
                log.warning("Не удалось определить глобальный диапазон Z. Используется [0,1].")
                global_z_min_finite, global_z_max_finite = 0, 1
                if not any(np.any(np.isfinite(res.get('zi_smoothed', np.array([])))) for res in valid_results_list):
                    log.error("Нет конечных данных для построения ни на одной из поверхностей.")
                    self._restore_ui_after_plotting(success=False, message="Ошибка данных: Нет данных для поверхностей.")
                    QMessageBox.warning(self,"Ошибка данных","После обработки нет данных для построения поверхностей.")
                    return
            
            if abs(global_z_max_finite - global_z_min_finite) < 1e-9: 
                delta = abs(global_z_min_finite) * 0.1 if global_z_min_finite != 0 else 0.1
                delta = max(delta, 1e-9) 
                global_z_min_finite -= delta
                global_z_max_finite += delta

            base_cmap_name = valid_results_list[0]['params'].get('cmap', DEFAULT_PARAMS['cmap'])
            try:
                cmap = mpl_colormaps[base_cmap_name]
            except KeyError: 
                log.warning(f"Неизвестная карта цветов '{base_cmap_name}', используется 'viridis'.")
                base_cmap_name = 'viridis'
                cmap = mpl_colormaps[base_cmap_name]

            norm = Normalize(vmin=global_z_min_finite, vmax=global_z_max_finite) 

            plot_titles_parts = [] 
            actual_plots_drawn = 0 
            for i, single_result in enumerate(valid_results_list):
                xi = single_result['xi']
                yi = single_result['yi']
                zi_smoothed = single_result['zi_smoothed']
                current_file_params = single_result['params']

                if not np.any(np.isfinite(zi_smoothed)):
                    log.warning(f"Пропуск отрисовки для {current_file_params.get('filename', 'unknown_file')} - нет конечных данных Z.")
                    continue

                edge_color_idx = i % len(DISTINCT_EDGE_COLORS)
                current_edge_color = DISTINCT_EDGE_COLORS[edge_color_idx] if not is_difference_plot else '#333333'

                surf_artist = self.ui.ax.plot_surface(
                    xi, yi, zi_smoothed.T, 
                    cmap=cmap, norm=norm,
                    antialiased=True, shade=True, alpha=0.8, 
                    rstride=current_file_params['plot_stride'],
                    cstride=current_file_params['plot_stride'],
                    # edgecolor=current_edge_color, linewidth=0.2 if is_difference_plot else 0.1, 
                    rasterized=True 
                )
                
                filename_for_map = current_file_params.get('filename') 
                if is_difference_plot and 'custom_title_suffix' in current_file_params:
                     filename_for_map = current_file_params['custom_title_suffix']
                elif not filename_for_map: 
                    filename_for_map = f'График {i+1}_noname'

                self.surface_map[surf_artist] = filename_for_map
                
                if not is_difference_plot: 
                    plot_titles_parts.append(current_file_params.get('filename', f'График {i+1}'))
                actual_plots_drawn +=1

            if actual_plots_drawn == 0: 
                log.error("Ни один график не был отрисован из-за отсутствия данных.")
                self._restore_ui_after_plotting(success=False, message="Нет данных для отрисовки.")
                QMessageBox.warning(self,"Ошибка данных","Нет данных для отрисовки ни на одной из поверхностей.")
                return

            first_valid_params = valid_results_list[0]['params']
            x_col_name = first_valid_params.get('x_col', 'X')
            y_col_name = first_valid_params.get('y_col', 'Y')
            self.ui.ax.set_xlabel(f"{x_col_name}")
            self.ui.ax.set_ylabel(f"{y_col_name}")
            
            z_label_text = "Z" 
            if 'plot_type_display' in first_valid_params: 
                z_label_text = first_valid_params['plot_type_display']
            elif not is_difference_plot: 
                ptype_from_params = first_valid_params.get('plot_type', 'magnitude')
                if ptype_from_params == "real": z_label_text = "Re(Z)"
                elif ptype_from_params == "imaginary": z_label_text = "Im(Z)"
                else: z_label_text = "|Z|" 
            self.ui.ax.set_zlabel(z_label_text)

            title_str = ""
            if 'custom_title_suffix' in first_valid_params: 
                title_str = first_valid_params['custom_title_suffix']
            elif not is_difference_plot:
                title_str_base = z_label_text 
                title_str = f"3D Импеданс ({title_str_base})"
                if plot_titles_parts:
                    joined_parts = ', '.join(os.path.basename(p) for p in plot_titles_parts)
                    if len(joined_parts) > 60: 
                        title_str += f" - {joined_parts[:57]}..."
                    else:
                        title_str += f" - {joined_parts}"
            else: 
                title_str = f"График разницы ({z_label_text})"
            
            if not is_difference_plot and first_valid_params.get('smooth_sigma', 0) > 0: 
                 title_str += f"\nSigma сглаживания: {first_valid_params['smooth_sigma']:.2f}"
            self.ui.ax.set_title(title_str, fontsize=9)

            z_range_overall = global_z_max_finite - global_z_min_finite
            buffer_overall = z_range_overall * 0.05 if z_range_overall > 1e-9 else 0.1
            display_z_min_final = global_z_min_finite - buffer_overall
            if not is_difference_plot and global_z_min_finite >= -1e-9 and global_z_min_finite < z_range_overall * 0.2 : 
                 display_z_min_final = min(0, global_z_min_finite - buffer_overall) 
            self.ui.ax.set_zlim(display_z_min_final, global_z_max_finite + buffer_overall)

            if self.cbar:
                try: self.cbar.remove()
                except Exception as e_cbar: log.warning(f"Не удалось удалить старый colorbar: {e_cbar}")
            mappable = plt.cm.ScalarMappable(cmap=cmap, norm=norm)
            mappable.set_array([]) 
            self.cbar = self.ui.figure.colorbar(mappable, ax=self.ui.ax, shrink=0.6, aspect=15, label=f'{z_label_text}') 

            try:
                text_color = self.palette().color(QPalette.ColorRole.WindowText).name()
                self.cbar.ax.yaxis.label.set_color(text_color)
                self.cbar.ax.tick_params(axis='y', colors=text_color)
                self.cbar.outline.set_edgecolor(text_color)
            except Exception: pass 

            self.ui.ax.view_init(elev=30, azim=110) 
            self.ui.canvas.draw_idle() 
            self._restore_ui_after_plotting(success=True, message="График(и) успешно построен(ы).")

        except Exception as e:
            log.exception("Ошибка во время отрисовки графика(ов) в GUI")
            error_msg = f"Ошибка отрисовки: {type(e).__name__}: {e}"
            self._restore_ui_after_plotting(success=False, message=error_msg)
            QMessageBox.critical(self, "Ошибка отрисовки", f"Не удалось отобразить график(и):\n{error_msg}")


    @pyqtSlot(str)
    def _on_plotting_error(self, error_message):
        log.error(f"Ошибка от рабочего потока: {error_message}")
        self._restore_ui_after_plotting(success=False, message=f"Ошибка обработки: {error_message.splitlines()[0]}")
        QMessageBox.critical(self, "Ошибка обработки данных", error_message)

    def _restore_ui_after_plotting(self, success=False, message="Готово"):
        self.ui.progressBar.setVisible(False)
        self.ui.plot_button.setText(" Построить график")
        self._set_controls_enabled(True) 
        self.ui.load_button.setEnabled(True) 
        self.update_status(message)
        
        self.ui.save_plot_button.setEnabled(success and self.ui.ax.has_data())


    def _save_plot(self):
        if not self.ui.ax or not self.ui.ax.has_data(): 
             QMessageBox.warning(self, "Нет графика", "Нечего сохранять. Сначала постройте график(и)."); return

        default_filename = "plot.png"
        current_title = self.ui.ax.get_title()
        if current_title:
            safe_title = "".join(c for c in current_title if c.isalnum() or c in (' ', '_', '-', '%', '.')).strip()
            safe_title = safe_title.replace(' ', '_').replace('\n', '').replace('%', 'perc').replace('относ.', 'vs')
            while "__" in safe_title: safe_title = safe_title.replace("__", "_")
            default_filename = f"{safe_title[:60]}.png" 
        elif self.current_plots_data and self.current_plots_data[0] and 'params' in self.current_plots_data[0]:
            base_filename_part = os.path.splitext(os.path.basename(self.current_plots_data[0]['params']['filename']))[0]
            plot_type_suffix = self.current_plots_data[0]['params'].get('plot_type', 'data')
            default_filename = f"{base_filename_part}_{plot_type_suffix}_3D.png"
            if len(self.current_plots_data) > 1 and not (self.comparison_results and not self.comparison_results.get('error')):
                 default_filename = f"{base_filename_part}_and_others_{plot_type_suffix}_3D.png"

        filepath, _ = QFileDialog.getSaveFileName(
            self, "Сохранить график как...", default_filename,
            "PNG (*.png);;JPEG (*.jpg *.jpeg);;PDF (*.pdf);;SVG (*.svg);;All Files (*)"
        )
        if not filepath: return

        self.update_status(f"Сохранение графика в {filepath}...")
        QApplication.instance().setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            bg_color = self.ui.figure.get_facecolor()
            try: self.ui.figure.tight_layout(pad=0.5) 
            except Exception as e_layout: log.warning(f"Не удалось применить tight_layout перед сохранением: {e_layout}")
            self.ui.figure.savefig(filepath, dpi=300, bbox_inches='tight', pad_inches=0.1, facecolor=bg_color)
            self.update_status(f"График сохранен в {filepath}")
            QMessageBox.information(self, "Сохранено", f"График сохранен:\n{filepath}")
        except Exception as e:
            log.exception("Ошибка сохранения файла графика")
            self.update_status(f"Ошибка сохранения: {e}")
            QMessageBox.critical(self, "Ошибка сохранения", f"Не удалось сохранить файл графика:\n{e}")
        finally:
            QApplication.instance().restoreOverrideCursor()

    def _perform_comparison(self):
        if not self.current_plots_data or len(self.current_plots_data) < 2 \
           or self.current_plots_data[0] is None or self.current_plots_data[1] is None:
            QMessageBox.warning(self, "Нет данных для сравнения",
                                "Необходимо как минимум два успешно загруженных и обработанных набора данных.\n"
                                "Сравнение будет произведено между первыми двумя наборами.")
            self.comparison_results = {'error': "Недостаточно данных для сравнения."} 
            self._set_controls_enabled(True) 
            return

        data1 = self.current_plots_data[0]
        data2 = self.current_plots_data[1]

        filename1_short = os.path.basename(data1['params']['filename'])
        filename2_short = os.path.basename(data2['params']['filename'])

        self.update_status(f"Сравнение '{filename1_short}' и '{filename2_short}'...")
        QApplication.instance().setOverrideCursor(Qt.CursorShape.WaitCursor)
        
        self.comparison_results = self.comparison_processor.compare_surfaces(data1, data2)
        
        QApplication.instance().restoreOverrideCursor()

        if self.comparison_results.get('error'):
            QMessageBox.critical(self, "Ошибка сравнения", self.comparison_results['error'])
            self.update_status(f"Ошибка сравнения: {self.comparison_results.get('ref_filename','Файл1')} vs {self.comparison_results.get('comp_filename','Файл2')}: {self.comparison_results['error']}")
        else:
            metrics = self.comparison_results['metrics']
            ref_file = self.comparison_results['ref_filename'] 
            comp_file = self.comparison_results['comp_filename']
            
            metrics_text = (
                f"Результаты сравнения:\n"
                f"  Эталон (1): {os.path.basename(ref_file)}\n"
                f"  Сравнение (2): {os.path.basename(comp_file)}\n\n"
                f"Среднее абсолютное отклонение (MAD): {metrics.get('mean_absolute_difference', float('nan')):.4g}\n"
                f"Средняя абсолютная процентная ошибка (MAPE): {metrics.get('mean_absolute_percentage_difference', float('nan')):.2f} %\n"
                f"Среднеквадратичное отклонение (RMSE): {metrics.get('rmse', float('nan')):.4g}"
            )
            QMessageBox.information(self, "Результаты сравнения", metrics_text)
            self.update_status(f"Сравнение '{os.path.basename(ref_file)}' и '{os.path.basename(comp_file)}' завершено.")
        
        self._set_controls_enabled(True) 

    def _plot_difference_surface(self, plot_type='percentage'):
        if not self.comparison_results or self.comparison_results.get('error'):
            QMessageBox.warning(self, "Нет данных для отображения", "Сначала успешно выполните сравнение.")
            return

        ref_name = os.path.basename(self.comparison_results.get('ref_filename', 'Эталон'))
        comp_name = os.path.basename(self.comparison_results.get('comp_filename', 'Сравнение'))

        if plot_type == 'percentage':
            z_data = self.comparison_results.get('perc_diff_surface')
            z_label_display = "% Отклонения"
            title_suffix = (f"% Отклонение: {comp_name} относ. {ref_name}")
        elif plot_type == 'absolute':
            z_data = self.comparison_results.get('abs_diff_surface')
            z_label_display = "Абс. Отклонение"
            title_suffix = (f"Абс. Отклонение: {comp_name} vs {ref_name}")
        else:
            log.error(f"Неизвестный тип графика для разницы: {plot_type}")
            return

        if z_data is None or not np.any(np.isfinite(z_data)):
            QMessageBox.warning(self, "Нет данных для графика",
                                f"Разностные данные ({z_label_display}) не содержат конечных значений для построения. "
                                "Это может произойти, если, например, все значения эталона были нулевыми при расчете % отклонения, "
                                "или произошла ошибка при расчете разницы.")
            return
            
        if not self.current_plots_data or not self.current_plots_data[0] or 'params' not in self.current_plots_data[0]:
            log.error("Не найдены базовые параметры для построения графика разницы (из current_plots_data[0]).")
            QMessageBox.critical(self, "Ошибка", "Не удалось получить базовые параметры для построения графика разницы.")
            return
            
        base_params = self.current_plots_data[0]['params'].copy()
        base_params['plot_type_display'] = z_label_display 
        base_params['custom_title_suffix'] = title_suffix 
        base_params['filename'] = title_suffix 

        diff_plot_data_list = [{
            'xi': self.comparison_results['xi'],
            'yi': self.comparison_results['yi'],
            'zi_smoothed': z_data, 
            'params': base_params
        }]
        
        self.update_status(f"Построение графика: {title_suffix}...")
        self._on_plotting_finished(diff_plot_data_list, is_difference_plot=True)


    def _collect_settings(self):
        settings_dict = {
            PARAMS_PROCESSING: {
                'grid_res': self.ui.grid_res_spinbox.value(),
                'outlier_k': self.ui.outlier_k_spinbox.value(),
                'outlier_std': self.ui.outlier_std_spinbox.value(),
                'smoothing_sigma': self.ui.smoothing_sigma_spinbox.value(),
            },
            PARAMS_PLOT: {
                'cmap': self.ui.cmap_combo.currentText(),
                'plot_stride': self.ui.plot_stride_spinbox.value(),
            },
            'selected_columns': { 
                'x_col': self.ui.x_combo.currentText(),
                'y_col': self.ui.y_combo.currentText(),
                'real_z_col': self.ui.real_z_combo.currentText(),
                'imag_z_col': self.ui.imag_z_combo.currentText(),
            }
        }
        return settings_dict

    def _apply_settings(self, settings_data):
        proc_params = settings_data.get(PARAMS_PROCESSING, {})
        plot_params = settings_data.get(PARAMS_PLOT, {})
        selected_cols = settings_data.get('selected_columns', {})

        self.ui.grid_res_spinbox.setValue(proc_params.get('grid_res', DEFAULT_PARAMS['grid_res']))
        self.ui.outlier_k_spinbox.setValue(proc_params.get('outlier_k', DEFAULT_PARAMS['outlier_k']))
        self.ui.outlier_std_spinbox.setValue(proc_params.get('outlier_std', DEFAULT_PARAMS['outlier_std']))
        self.ui.smoothing_sigma_spinbox.setValue(proc_params.get('smoothing_sigma', DEFAULT_PARAMS['smoothing_sigma']))

        cmap_setting = plot_params.get('cmap', DEFAULT_PARAMS['cmap'])
        if self.ui.cmap_combo.findText(cmap_setting) >= 0:
            self.ui.cmap_combo.setCurrentText(cmap_setting)
        elif self.ui.cmap_combo.count() > 0: 
            self.ui.cmap_combo.setCurrentIndex(0)

        self.ui.plot_stride_spinbox.setValue(plot_params.get('plot_stride', DEFAULT_PARAMS['plot_stride']))

        if selected_cols and self.datasets:
            def set_combo_if_item_exists(combo, text_to_set):
                if combo.count() == 0: return 
                all_items = [combo.itemText(i) for i in range(combo.count())]
                if text_to_set and text_to_set in all_items:
                    combo.setCurrentText(text_to_set)
                elif combo.count() > 0: 
                    if "" in all_items: combo.setCurrentText("")
                    else: combo.setCurrentIndex(0) 
            
            set_combo_if_item_exists(self.ui.x_combo, selected_cols.get('x_col',''))
            set_combo_if_item_exists(self.ui.y_combo, selected_cols.get('y_col',''))
            set_combo_if_item_exists(self.ui.real_z_combo, selected_cols.get('real_z_col',''))
            set_combo_if_item_exists(self.ui.imag_z_combo, selected_cols.get('imag_z_col',''))
        elif selected_cols and not self.datasets:
            log.warning("Попытка применить настройки колонок до загрузки данных. Настройки колонок будут проигнорированы до загрузки файла.")

        log.info("Настройки параметров применены."); self.update_status("Настройки загружены.")


    def _save_window_settings(self):
        settings = QSettings()
        settings.setValue(SETTINGS_GEOMETRY, self.saveGeometry())
        settings.setValue(SETTINGS_STATE, self.saveState())

    def _load_window_settings(self):
        settings = QSettings()
        geometry = settings.value(SETTINGS_GEOMETRY)
        state = settings.value(SETTINGS_STATE)
        if geometry: self.restoreGeometry(geometry)
        if state and isinstance(state, (bytes, bytearray)):
            try: self.restoreState(state)
            except Exception as e: log.warning(f"Не удалось восстановить состояние окна: {e}")

    def _save_app_settings_dialog(self):
        settings = QSettings()
        start_dir = settings.value(SETTINGS_LAST_SETTINGS_DIR, QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DocumentsLocation))
        start_dir = start_dir if os.path.isdir(start_dir) else QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DocumentsLocation)

        filepath, _ = QFileDialog.getSaveFileName(self, "Сохранить настройки как...", start_dir, "JSON (*.json);;All (*)")
        if filepath:
            if not filepath.lower().endswith('.json'): filepath += '.json'
            try:
                with open(filepath, 'w', encoding='utf-8') as f:
                    json.dump(self._collect_settings(), f, indent=4, ensure_ascii=False)
                settings.setValue(SETTINGS_LAST_SETTINGS_DIR, os.path.dirname(filepath))
                self.update_status(f"Настройки сохранены в {os.path.basename(filepath)}")
            except Exception as e:
                QMessageBox.critical(self, "Ошибка", f"Не удалось сохранить настройки:\n{e}")

    def _load_app_settings_dialog(self):
        settings = QSettings()
        start_dir = settings.value(SETTINGS_LAST_SETTINGS_DIR, QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DocumentsLocation))
        start_dir = start_dir if os.path.isdir(start_dir) else QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DocumentsLocation)

        filepath, _ = QFileDialog.getOpenFileName(self, "Загрузить настройки", start_dir, "JSON (*.json);;All (*)")
        if filepath:
            try:
                with open(filepath, 'r', encoding='utf-8') as f:
                    settings_data = json.load(f)
                self._apply_settings(settings_data) 
                if self.datasets and 'selected_columns' in settings_data:
                    columns_from_first_file = self.datasets[0].columns.tolist()
                    self._guess_columns(columns_from_first_file) 
                    saved_cols = settings_data['selected_columns']
                    
                    def apply_saved_col(combo, key):
                        current_cols = [combo.itemText(i) for i in range(combo.count())]
                        if saved_cols.get(key,'') in current_cols: 
                            combo.setCurrentText(saved_cols[key])
                    
                    apply_saved_col(self.ui.x_combo, 'x_col')
                    apply_saved_col(self.ui.y_combo, 'y_col')
                    apply_saved_col(self.ui.real_z_combo, 'real_z_col')
                    apply_saved_col(self.ui.imag_z_combo, 'imag_z_col')

                settings.setValue(SETTINGS_LAST_SETTINGS_DIR, os.path.dirname(filepath))
            except Exception as e:
                QMessageBox.critical(self, "Ошибка", f"Не удалось загрузить настройки:\n{e}")

    def closeEvent(self, event):
        if self.plotting_thread and self.plotting_thread.isRunning():
            reply = QMessageBox.question(self, 'Выход', "Идет обработка. Прервать и выйти?",
                                         QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                         QMessageBox.StandardButton.No)
            if reply == QMessageBox.StandardButton.Yes: 
                if self.plotting_worker:
                    log.info("Запрос на остановку рабочего потока из closeEvent.")
                    self.plotting_worker.stop() 

                QCoreApplication.processEvents() 

                if self.plotting_thread: 
                    log.info("Попытка штатно завершить поток обработки из closeEvent.")
                    self.plotting_thread.quit() 
                    if not self.plotting_thread.wait(2000): 
                        log.warning("Поток обработки не завершился штатно в closeEvent, будет терминирован.")
                        self.plotting_thread.terminate() 
                        self.plotting_thread.wait() 
                self._save_window_settings()
                event.accept() 
            else:
                event.ignore() 
        else: 
            self._save_window_settings()
            event.accept()

    def _on_hover_3d(self, event):
        if event.inaxes == self.ui.ax:
            found_artist_filename = None
            sorted_artists = list(self.surface_map.items())
            try:
                # Sort by zorder; higher zorder means drawn on top
                # This might not be perfectly reliable if zorders are not explicitly set or are equal
                sorted_artists.sort(key=lambda item: item[0].get_zorder() if hasattr(item[0], 'get_zorder') else 0, reverse=True)
            except Exception: # Fallback to simple reverse if sorting fails
                sorted_artists.reverse()

            for artist, filename in sorted_artists:
                # artist.contains(event) returns (bool, dict_with_info)
                contains, pick_info = artist.contains(event)
                if contains:
                    found_artist_filename = filename
                    break # Found the topmost artist under the mouse

            if found_artist_filename:
                # Show a QToolTip. Use global coordinates.
                if hasattr(event, 'mouseevent') and event.mouseevent is not None:
                    canvas_pos = QPoint(int(event.mouseevent.x), int(event.mouseevent.y))
                    global_pos = self.ui.canvas.mapToGlobal(canvas_pos)
                    QToolTip.showText(global_pos, found_artist_filename, self.ui.canvas)
                else: # Fallback if mouseevent is not available
                    QToolTip.showText(QCursor.pos(), found_artist_filename, self.ui.canvas)
            else:
                QToolTip.hideText() # Hide if mouse is not over any known surface
        else:
            QToolTip.hideText() # Hide if mouse is not over the 3D axes at all
