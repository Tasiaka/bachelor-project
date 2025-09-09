import logging
import numpy as np
import pandas as pd
from PyQt6.QtCore import QObject, pyqtSignal, pyqtSlot
import sys
import traceback 
import time
import os

try:
    from data_processing import DataProcessor
except ImportError:
    logging.critical("Не удалось импортировать DataProcessor. Убедитесь, что data_processing.py находится в том же каталоге.")
    raise

log = logging.getLogger(__name__)

PROGRESS_WEIGHT_MAGNITUDE = 10
PROGRESS_WEIGHT_PREPARE = 15
PROGRESS_WEIGHT_OUTLIERS = 25
PROGRESS_WEIGHT_INTERPOLATE = 30
PROGRESS_WEIGHT_SMOOTH = 15
PROGRESS_WEIGHT_DATA_PREP_3D = 5


class PlottingWorker(QObject):
    finished = pyqtSignal(object)
    error = pyqtSignal(str)
    progress = pyqtSignal(int, str)

    def __init__(self, processor: DataProcessor, jobs_to_process):
        super().__init__()
        if not isinstance(processor, DataProcessor):
            raise TypeError("processor должен быть экземпляром DataProcessor")
        self.processor = processor
        self.jobs_to_process = jobs_to_process
        self.is_running = True 
        self._original_report_status = self.processor.report_status

    def _update_progress_for_step(self, base_overall_progress, weight_current_step, num_total_jobs, job_index, current_filename, message_step):
        progress_for_this_step_in_file = (weight_current_step / num_total_jobs)
        current_overall_progress = int(base_overall_progress + progress_for_this_step_in_file)
        status_message = f"Файл {job_index+1}/{num_total_jobs} ({current_filename}): {message_step}"
        self.progress.emit(current_overall_progress, status_message)

    @pyqtSlot()
    def run(self):
        results_list = [] 
        num_total_jobs = len(self.jobs_to_process)
        original_processor_report_status = self.processor.report_status
        current_filename_for_error = "N/A" 
        job_index_for_error = -1 

        try:
            for job_index, job_desc in enumerate(self.jobs_to_process):
                job_index_for_error = job_index
                if not self.is_running: 
                    log.info("Обработка прервана пользователем (в цикле по файлам).")
                    break 

                if job_desc is None:
                    log.warning(f"Пропущено невалидное задание с индексом {job_index}.")
                    results_list.append(None)
                    continue

                data_df = job_desc['data_df']
                current_params = job_desc['params']
                current_filename = current_params.get('filename', f'Файл {job_index+1}')
                current_filename_for_error = current_filename
                plot_type = current_params.get('plot_type', 'magnitude')

                log.info(f"Начало обработки файла: {current_filename} ({job_index+1}/{num_total_jobs}), тип графика: {plot_type}")
                base_progress_overall_before_file = int((job_index / num_total_jobs) * 100)
                
                def custom_report_status_for_processor(message_from_processor):
                    pass
                self.processor.report_status = custom_report_status_for_processor
                
                z_data_for_processing = None
                progress_message_suffix = ""

                if plot_type == "real":
                    progress_message_suffix = f"Получение Re(Z) из '{current_params['real_z_col']}'..."
                    self._update_progress_for_step(base_progress_overall_before_file, PROGRESS_WEIGHT_MAGNITUDE, num_total_jobs, job_index, current_filename, progress_message_suffix)
                    try:
                        z_data_for_processing = pd.to_numeric(data_df[current_params['real_z_col']], errors='coerce')
                        if z_data_for_processing.isnull().all():
                             raise ValueError(f"Колонка '{current_params['real_z_col']}' для Re(Z) содержит только некорректные значения или пуста.")
                        log.info(f"Данные Re(Z) взяты из колонки '{current_params['real_z_col']}' для файла {current_filename}.")
                    except KeyError:
                        raise KeyError(f"Не найдена колонка '{current_params['real_z_col']}' для Re(Z) в файле {current_filename}.")
                    except Exception as e_val:
                        raise ValueError(f"Ошибка при чтении Re(Z) из '{current_params['real_z_col']}' в '{current_filename}': {e_val}")

                elif plot_type == "imaginary":
                    progress_message_suffix = f"Получение Im(Z) из '{current_params['imag_z_col']}'..."
                    self._update_progress_for_step(base_progress_overall_before_file, PROGRESS_WEIGHT_MAGNITUDE, num_total_jobs, job_index, current_filename, progress_message_suffix)
                    try:
                        z_data_for_processing = pd.to_numeric(data_df[current_params['imag_z_col']], errors='coerce')
                        if z_data_for_processing.isnull().all():
                             raise ValueError(f"Колонка '{current_params['imag_z_col']}' для Im(Z) содержит только некорректные значения или пуста.")
                        log.info(f"Данные Im(Z) взяты из колонки '{current_params['imag_z_col']}' для файла {current_filename}.")
                    except KeyError:
                        raise KeyError(f"Не найдена колонка '{current_params['imag_z_col']}' для Im(Z) в файле {current_filename}.")
                    except Exception as e_val:
                        raise ValueError(f"Ошибка при чтении Im(Z) из '{current_params['imag_z_col']}' в '{current_filename}': {e_val}")
                
                elif plot_type == "magnitude":
                    progress_message_suffix = "Вычисление |Z|..."
                    self._update_progress_for_step(base_progress_overall_before_file, PROGRESS_WEIGHT_MAGNITUDE, num_total_jobs, job_index, current_filename, progress_message_suffix)
                    z_data_for_processing = self.processor.calculate_magnitude(data_df, current_params['real_z_col'], current_params['imag_z_col'])
                    log.info(f"|Z| вычислен для файла {current_filename}.")
                else:
                    raise ValueError(f"Неизвестный тип графика '{plot_type}' для файла {current_filename}.")

                if not self.is_running: break

                current_base_progress = base_progress_overall_before_file + int(PROGRESS_WEIGHT_MAGNITUDE / num_total_jobs)
                self._update_progress_for_step(current_base_progress, PROGRESS_WEIGHT_PREPARE, num_total_jobs, job_index, current_filename, "Подготовка данных...")
                x_clean, y_clean, z_clean = self.processor.prepare_data(data_df, current_params['x_col'], current_params['y_col'], z_data_for_processing)
                if not self.is_running: break

                current_base_progress += int(PROGRESS_WEIGHT_PREPARE / num_total_jobs)
                self._update_progress_for_step(current_base_progress, PROGRESS_WEIGHT_OUTLIERS, num_total_jobs, job_index, current_filename, "Удаление выбросов...")
                x_filt, y_filt, z_filt = self.processor.remove_outliers_kdtree(
                    x_clean, y_clean, z_clean,
                    current_params['k_neighbors'],
                    current_params['outlier_std']
                )
                if not self.is_running: break

                current_base_progress += int(PROGRESS_WEIGHT_OUTLIERS / num_total_jobs)
                self._update_progress_for_step(current_base_progress, PROGRESS_WEIGHT_INTERPOLATE, num_total_jobs, job_index, current_filename, "Интерполяция...")
                xi, yi, zi_interp = self.processor.interpolate_grid(
                    x_filt, y_filt, z_filt,
                    current_params['grid_res'],
                )
                if not self.is_running: break

                current_base_progress += int(PROGRESS_WEIGHT_INTERPOLATE / num_total_jobs)
                self._update_progress_for_step(current_base_progress, PROGRESS_WEIGHT_SMOOTH, num_total_jobs, job_index, current_filename, "Сглаживание...")
                zi_smoothed = self.processor.smooth_grid(zi_interp, current_params['smooth_sigma'])
                if not self.is_running: break

                current_base_progress += int(PROGRESS_WEIGHT_SMOOTH / num_total_jobs)
                self._update_progress_for_step(current_base_progress, PROGRESS_WEIGHT_DATA_PREP_3D, num_total_jobs, job_index, current_filename, "Расчет пределов Z...")

                if not np.any(np.isfinite(zi_smoothed)):
                    log.warning(f"После сглаживания для файла {current_filename} (тип: {plot_type}) нет данных для построения. Файл будет пропущен.")
                    results_list.append(None) 
                    continue 

                z_min_on_surface = np.nanmin(zi_smoothed) 
                z_max_on_surface = np.nanmax(zi_smoothed) 

                single_result = {
                    'xi': xi, 'yi': yi,
                    'zi_smoothed': zi_smoothed,
                    'z_min': z_min_on_surface,
                    'z_max': z_max_on_surface,
                    'params': current_params
                }
                results_list.append(single_result)
                log.info(f"Файл {current_filename} (тип: {plot_type}) успешно обработан.")
            
            self.processor.report_status = original_processor_report_status

            if not self.is_running: 
                log.info("Обработка прервана пользователем (после цикла).")
                self.finished.emit(results_list) 
                return

            self.progress.emit(100, "Вся обработка завершена.")
            self.finished.emit(results_list) 

        except Exception as e:
            self.processor.report_status = original_processor_report_status
            log.exception(f"Критическая ошибка в рабочем потоке при обработке файла (индекс {job_index_for_error}, имя {current_filename_for_error})")
            error_msg_detail = f"Ошибка при обработке файла '{current_filename_for_error}':\n{type(e).__name__}: {e}"
            try:
                exc_type, exc_value, exc_traceback = sys.exc_info()
                tb_list = traceback.format_tb(exc_traceback)
                if tb_list:
                    last_frame_info = tb_list[-1].strip() 
                    error_msg_detail += f"\n(Детали: {last_frame_info})"
            except Exception as tb_exc:
                log.warning(f"Не удалось получить детали traceback: {tb_exc}")
            self.finished.emit(error_msg_detail)
        finally:
            self.processor.report_status = original_processor_report_status
            self.is_running = False 

    def stop(self):
        self.is_running = False
        log.info("Сигнал остановки установлен для рабочего потока PlottingWorker.")