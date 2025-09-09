import os
import logging
import pandas as pd
import numpy as np
from scipy.spatial import KDTree
from scipy.ndimage import gaussian_filter
from scipy.interpolate import SmoothBivariateSpline

log = logging.getLogger(__name__)


class DataProcessor:
    def __init__(self, status_callback=None):
        self.report_status = status_callback if status_callback else log.info

    def load_data(self, filepath):
        self.report_status(f"Загрузка файла: {filepath}")
        try:
            data = pd.read_csv(filepath)
            self.report_status(f"Файл '{os.path.basename(filepath)}' успешно загружен. Найдено колонок: {len(data.columns)}")
            return data
        except Exception as e:
            log.exception(f"Ошибка загрузки файла {filepath}")
            raise ValueError(f"Не удалось загрузить файл:\n{e}")

    def calculate_magnitude(self, df, real_col, imag_col):
        try:
            real_z = pd.to_numeric(df[real_col], errors='coerce')
            imag_z = pd.to_numeric(df[imag_col], errors='coerce')
            
            if real_z.isnull().all() and imag_z.isnull().all():
                raise ValueError(f"Обе колонки '{real_col}' и '{imag_col}' содержат только некорректные значения или пусты.")
            
            magnitude = np.sqrt(real_z**2 + imag_z**2)
            return magnitude
        except KeyError as e: 
            log.error(f"Колонка не найдена при вычислении |Z|: {e}")
            raise KeyError(f"Не удалось найти колонку для вычисления |Z|: {e}")
        except Exception as e:
            log.exception("Ошибка при вычислении |Z|")
            raise ValueError(f"Ошибка при вычислении или преобразовании данных |Z|:\n{e}")

    def prepare_data(self, df, x_col, y_col, z_values_series):
        try:
            x_data = pd.to_numeric(df[x_col], errors='coerce').values
            y_data = pd.to_numeric(df[y_col], errors='coerce').values
            z_data = z_values_series.values

            combined = np.vstack((x_data, y_data, z_data)).T
            finite_mask = np.all(np.isfinite(combined), axis=1)

            x_clean = combined[finite_mask, 0]
            y_clean = combined[finite_mask, 1]
            z_clean = combined[finite_mask, 2]

            removed_count = len(x_data) - len(x_clean)
            self.report_status(f"Удалено {removed_count} строк с NaN/inf на этапе подготовки. Осталось точек: {len(x_clean)}")

            if len(x_clean) < 3: 
                log.warning(f"После первичной очистки осталось {len(x_clean)} точек. Это может привести к ошибкам на последующих этапах.")
            return x_clean, y_clean, z_clean

        except KeyError as e:
            log.error(f"Колонка не найдена при подготовке данных: {e}")
            raise KeyError(f"Не удалось найти колонку при подготовке данных: {e}")
        except Exception as e:
            log.exception("Ошибка при подготовке данных")
            raise ValueError(f"Ошибка при извлечении или преобразовании данных:\n{e}")

    def remove_outliers_kdtree(self, x, y, z, k, std_multiplier):
        if std_multiplier <= 1e-9:
            self.report_status("Множитель Std для выбросов равен нулю или очень мал, пропуск шага удаления выбросов.")
            if len(x) < 3:
                raise ValueError(f"После первичной очистки и пропуска удаления выбросов осталось слишком мало точек ({len(x)} < 3).")
            return x, y, z

        if len(x) < k + 1: 
            self.report_status(f"Недостаточно точек ({len(x)}) для удаления выбросов с k={k}. Пропуск шага.")
            if len(x) < 3:
                 raise ValueError(f"Недостаточно точек для анализа выбросов и последующей обработки ({len(x)} < 3).")
            return x, y, z

        points = np.vstack((x, y)).T 
        try:
            tree = KDTree(points)
            try:
                dists, indices = tree.query(points, k=k + 1, workers=-1)
            except (TypeError, ValueError): 
                log.warning("Параллельный поиск соседей не поддерживается или k некорректно, используется одно ядро.")
                dists, indices = tree.query(points, k=k + 1, workers=1)

        except ValueError as e: 
             log.error(f"Ошибка KDTree: {e}. Возможно, все точки на одной прямой.")
             raise ValueError(f"Ошибка при построении KDTree: {e}\nВозможно, все точки лежат на одной прямой.")
        except Exception as e:
             log.exception("Неожиданная ошибка KDTree")
             raise RuntimeError(f"Неожиданная ошибка при поиске соседей: {e}")

        is_outlier = np.zeros(len(z), dtype=bool) 
        nan_neighbors_count = 0 
        zero_std_count = 0 

        for i in range(len(z)):
            neighbor_indices = indices[i, 1:] 
            neighbor_z_values = z[neighbor_indices]
            finite_neighbor_z = neighbor_z_values[np.isfinite(neighbor_z_values)] 

            if len(finite_neighbor_z) < 2: 
                nan_neighbors_count += 1
                continue 

            mean_neighbor_z = np.mean(finite_neighbor_z)
            std_neighbor_z = np.std(finite_neighbor_z)

            current_z = z[i]
            if not np.isfinite(current_z): 
                 is_outlier[i] = True
                 continue
            
            if std_neighbor_z < 1e-9:
                zero_std_count += 1
                if abs(current_z - mean_neighbor_z) > 1e-9:
                    is_outlier[i] = True
            else: 
                z_score_relative = abs(current_z - mean_neighbor_z) / std_neighbor_z
                if z_score_relative > std_multiplier: 
                    is_outlier[i] = True

        if nan_neighbors_count > 0:
             log.warning(f"У {nan_neighbors_count} точек было менее 2 конечных соседей для анализа выбросов.")
        if zero_std_count > 0:
            log.info(f"У соседей {zero_std_count} точек стандартное отклонение было близко к нулю.")

        x_filtered = x[~is_outlier]
        y_filtered = y[~is_outlier]
        z_filtered = z[~is_outlier]

        removed_count = np.sum(is_outlier)
        self.report_status(f"Удалено выбросов: {removed_count}. Осталось точек: {len(x_filtered)}")

        if len(x_filtered) < 3: 
            error_detail = f"После очистки выбросов (k={k}, std_mult={std_multiplier}) осталось слишком мало точек ({len(x_filtered)} < 3)."
            log.error(error_detail)
            raise ValueError(error_detail)


        return x_filtered, y_filtered, z_filtered

    def interpolate_grid(self, x, y, z, grid_resolution):
        if len(x) < 3:
            log.warning(f"Слишком мало точек для интерполяции ({len(x)}).")
            raise ValueError("Недостаточно точек для интерполяции (< 3).")

        xi_min, xi_max = np.min(x), np.max(x)
        yi_min, yi_max = np.min(y), np.max(y)

        xi = np.linspace(xi_min, xi_max, grid_resolution)
        yi = np.linspace(yi_min, yi_max, grid_resolution)
        xi_mesh, yi_mesh = np.meshgrid(xi, yi)

        try:
            smoothing_factor = None 
            
            if x.ndim != 1: x = x.flatten()
            if y.ndim != 1: y = y.flatten()
            if z.ndim != 1: z = z.flatten()

            if (np.all(x == x[0]) and np.all(y == y[0])) or \
               (len(np.unique(x)) < 2 or len(np.unique(y)) < 2):
                log.warning("Все точки X,Y совпадают или лежат на одной прямой. Сплайн может не построиться корректно.")
            
            spline = SmoothBivariateSpline(x, y, z, s=smoothing_factor, kx=3, ky=3) 
            zi_interp = spline(xi, yi, grid=True)

            nan_count = np.sum(np.isnan(zi_interp))
            if nan_count > 0:
                log.warning(f"Интерполированная сплайном сетка содержит {nan_count} NaN значений из {zi_interp.size}.")
            return xi_mesh, yi_mesh, zi_interp

        except Exception as e:
            log.exception("Ошибка во время интерполяции сглаживающим сплайном")
            if "Unknown s" in str(e) or " असमंजस (ERROR)" in str(e) or " mindestens kx" in str(e) or "m > (kx+1)*(ky+1)" in str(e):
                log.error(f"Ошибка построения сплайна: {e}. Точек: {len(x)}. Уникальных X: {len(np.unique(x))}, Y: {len(np.unique(y))}.")
                raise RuntimeError(f"Ошибка построения сплайна: {e}.\n"
                                    "Возможные причины: недостаточное количество или характер данных (например, все точки на одной линии), "
                                    "высокий уровень шума. Попробуйте изменить параметры обработки или данные.")
            raise RuntimeError(f"Ошибка во время интерполяции сглаживающим сплайном: {e}")

    def smooth_grid(self, zi, sigma):
        if sigma <= 1e-9:
            return zi

        nan_mask = np.isnan(zi) 
        
        if np.all(nan_mask):
            log.warning("Сетка для сглаживания содержит только NaN. Пропуск сглаживания.")
            return zi
            
        mean_finite = np.nanmean(zi)
        if not np.isfinite(mean_finite): mean_finite = 0 
        zi_filled = np.nan_to_num(zi, nan=mean_finite)

        if not np.any(np.isfinite(zi_filled)): 
             log.warning("Сетка для сглаживания (после заполнения NaN) не содержит конечных чисел. Пропуск сглаживания.")
             return zi

        try:
            zi_smoothed = gaussian_filter(zi_filled, sigma=sigma, mode='nearest') 
            zi_smoothed[nan_mask] = np.nan 
            return zi_smoothed
        except Exception as e:
            log.exception("Ошибка во время сглаживания")
            raise RuntimeError(f"Ошибка во время сглаживания gaussian_filter: {e}")
