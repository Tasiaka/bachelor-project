
import numpy as np
import logging

log = logging.getLogger(__name__)

class ComparisonProcessor:
    """
    A class to handle the comparison of two processed 3D surfaces.
    """
    def __init__(self):
        pass

    def compare_surfaces(self, data1, data2):
        """
        Compares two processed 3D surfaces.

        The first dataset (data1) is treated as the reference for calculating
        percentage differences.

        Args:
            data1 (dict): Dictionary containing processed data for the reference surface.
                          Expected keys: 'xi', 'yi', 'zi_smoothed', 
                                         'params' (dict, must contain 'filename').
            data2 (dict): Dictionary containing processed data for the comparison surface.
                          Expected keys: 'xi', 'yi', 'zi_smoothed',
                                         'params' (dict, must contain 'filename').

        Returns:
            dict: A dictionary containing comparison results.
                  If successful, keys are:
                    'xi': common_xi_grid (ndarray),
                    'yi': common_yi_grid (ndarray),
                    'abs_diff_surface': ndarray of absolute differences (data2 - data1),
                    'perc_diff_surface': ndarray of percentage differences 
                                         (((data2 - data1) / data1) * 100),
                    'metrics': {
                        'mean_absolute_difference': float,
                        'mean_absolute_percentage_difference': float (MAPE),
                        'rmse': float (Root Mean Square Error)
                    },
                    'ref_filename': str (filename from data1),
                    'comp_filename': str (filename from data2),
                    'error': None
                  If an error occurs, keys are:
                    'error': str (error message)
                    Other keys might be absent or None.
        """
        if not (data1 and data2 and
                all(k in data1 for k in ['xi', 'yi', 'zi_smoothed', 'params']) and
                all(k in data2 for k in ['xi', 'yi', 'zi_smoothed', 'params']) and
                'filename' in data1['params'] and 'filename' in data2['params']):
            log.error("Invalid input data structure for comparison.")
            return {'error': "Некорректная структура входных данных для сравнения."}

        xi1, yi1, zi1 = data1['xi'], data1['yi'], data1['zi_smoothed']
        xi2, yi2, zi2 = data2['xi'], data2['yi'], data2['zi_smoothed']
        filename1 = data1['params'].get('filename', 'Dataset 1')
        filename2 = data2['params'].get('filename', 'Dataset 2')

        # Grid compatibility check
        if not (xi1.shape == xi2.shape and yi1.shape == yi2.shape and zi1.shape == zi2.shape and \
                np.allclose(xi1, xi2) and np.allclose(yi1, yi2)):
            error_msg = (f"Сетки данных для '{filename1}' и '{filename2}' несовместимы для прямого сравнения.\n"
                         "Убедитесь, что X-Y диапазоны исходных данных очень близки и параметры обработки "
                         "(особенно разрешение сетки) одинаковы.")
            log.warning(error_msg)
            return {
                'error': error_msg,
                'ref_filename': filename1,
                'comp_filename': filename2
            }

        # Calculate differences
        abs_diff_values = zi2 - zi1 # This is the actual difference, not absolute yet for metrics

        # Percentage difference, handle division by zero in zi1
        perc_diff_values = np.full_like(zi1, np.nan)
        # Epsilon should be small relative to the typical scale of zi1 values.
        # Using a fixed small epsilon might be problematic if zi1 values are extremely small.
        # A more robust epsilon might be data-dependent, or users should be aware of this.
        epsilon = 1e-9
        mask_zi1_nonzero = np.abs(zi1) > epsilon
        perc_diff_values[mask_zi1_nonzero] = (abs_diff_values[mask_zi1_nonzero] / zi1[mask_zi1_nonzero]) * 100

        # Calculate metrics
        try:
            mean_abs_diff = np.nanmean(np.abs(abs_diff_values))
            # MAPE: Mean of absolute percentage errors
            mape = np.nanmean(np.abs(perc_diff_values))
            rmse = np.sqrt(np.nanmean(np.square(abs_diff_values)))
        except RuntimeWarning as rw:
            log.warning(f"RuntimeWarning во время расчета метрик сравнения: {rw}. "
                        "Это может произойти, если все значения в разностных массивах NaN "
                        "(например, если все zi1 были близки к нулю).")
            mean_abs_diff = np.nan
            mape = np.nan
            rmse = np.nan
        
        # Check if all metrics are NaN, which might indicate completely non-overlapping valid data for perc_diff
        if np.isnan(mape) and np.any(mask_zi1_nonzero): # if some zi1 were non-zero but mape is nan
             log.warning(f"MAPE is NaN for {filename1} vs {filename2}. Check for NaNs in perc_diff_values.")


        return {
            'xi': xi1,  # Grids are the same
            'yi': yi1,
            'abs_diff_surface': abs_diff_values, # Store the signed difference for flexibility
            'perc_diff_surface': perc_diff_values,
            'metrics': {
                'mean_absolute_difference': mean_abs_diff,
                'mean_absolute_percentage_difference': mape,
                'rmse': rmse
            },
            'ref_filename': filename1,
            'comp_filename': filename2,
            'error': None
        }