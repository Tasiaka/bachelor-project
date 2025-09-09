# ui_setup.py
import matplotlib.pyplot as plt
import logging
from PyQt6.QtWidgets import (QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel,
                             QComboBox, QPushButton, QFileDialog, QMessageBox, QDoubleSpinBox, QSpinBox,
                             QFormLayout, QStatusBar, QProgressBar, QStyleFactory, QStyle,
                             QSplitter, QSizePolicy, QGroupBox)
from PyQt6.QtCore import Qt, QCoreApplication, QSettings, QStandardPaths, QSize
from PyQt6.QtGui import QIcon, QAction

from matplotlib.figure import Figure
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.backends.backend_qtagg import NavigationToolbar2QT as NavigationToolbar

DEFAULT_PARAMS = {
    'grid_res': 150,
    'outlier_k': 0,
    'outlier_std': 0.0,
    'smoothing_sigma': 0.0,
    'cmap': 'viridis',
    'plot_stride': 5,
}

log = logging.getLogger(__name__)

class Ui_MainWindow(object):
    def setupUi(self, MainWindow: QMainWindow):
        if not MainWindow.objectName():
            MainWindow.setObjectName("ImpedancePlotterMainWindow")

        try:
            style = QCoreApplication.instance().style()
            if not style:
                log.warning("Стиль приложения не найден на раннем этапе, попытка создать Fusion.")
                style = QStyleFactory.create("Fusion")
        except Exception as e_style_init:
             log.warning(f"Не удалось получить или создать стиль приложения ({e_style_init}), используется Fusion как fallback.")
             style = QStyleFactory.create("Fusion")

        if not style:
            log.error("Критическая ошибка: не удалось создать стиль Fusion. Иконки могут отсутствовать или быть некорректными.")
            icon_load, icon_plot, icon_save_plot, icon_reset, icon_save_settings, icon_load_settings, icon_compare, icon_plot_diff = (QIcon(),)*8
        else:
            icon_load = style.standardIcon(QStyle.StandardPixmap.SP_DialogOpenButton)
            icon_plot = style.standardIcon(QStyle.StandardPixmap.SP_MediaPlay)
            icon_save_plot = style.standardIcon(QStyle.StandardPixmap.SP_DialogSaveButton)
            icon_reset = style.standardIcon(QStyle.StandardPixmap.SP_DialogResetButton)
            icon_save_settings = style.standardIcon(QStyle.StandardPixmap.SP_DriveHDIcon)
            icon_load_settings = style.standardIcon(QStyle.StandardPixmap.SP_BrowserReload)
            # Icons for new buttons (can be customized)
            icon_compare = style.standardIcon(QStyle.StandardPixmap.SP_ArrowForward) # Example icon
            icon_plot_diff = style.standardIcon(QStyle.StandardPixmap.SP_FileDialogDetailedView) # Example icon


        self.file_label = QLabel("Файл(ы): Не загружен(ы)", MainWindow)
        self.file_label.setObjectName("file_label")
        self.load_button = QPushButton(" Загрузить CSV", MainWindow)
        self.load_button.setIcon(icon_load)
        self.load_button.setToolTip("Загрузить CSV файл(ы) с данными измерений.")

        main_control_form_layout = QFormLayout()
        main_control_form_layout.setSpacing(4) # MODIFIED: Further reduced spacing
        # MODIFIED: Changed field growth policy
        main_control_form_layout.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)

        separator_label_cols = QLabel("Выбор колонок данных:")
        separator_label_cols.setStyleSheet("font-weight: bold; margin-top: 0px; margin-bottom: 0px;") # MODIFIED
        main_control_form_layout.addRow(separator_label_cols)

        self.x_combo = QComboBox(MainWindow)
        self.x_combo.setToolTip("Колонка для оси X (например, 'Frequency').\nПрименяется ко всем файлам.")
        self.x_combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.x_combo.setMinimumContentsLength(10)
        self.x_combo.setMaximumWidth(180) # MODIFIED
        main_control_form_layout.addRow("X:", self.x_combo)

        self.y_combo = QComboBox(MainWindow)
        self.y_combo.setToolTip("Колонка для оси Y (например, 'Magnetic field').\nПрименяется ко всем файлам.")
        self.y_combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.y_combo.setMinimumContentsLength(10)
        self.y_combo.setMaximumWidth(180) # MODIFIED
        main_control_form_layout.addRow("Y:", self.y_combo)

        self.real_z_combo = QComboBox(MainWindow)
        self.real_z_combo.setToolTip("Колонка с действительной частью импеданса Re(Z).\nПрименяется ко всем файлам.\nЕсли выбрана только эта колонка (без Im(Z)), будет построен график Re(Z).")
        self.real_z_combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.real_z_combo.setMinimumContentsLength(8)
        self.real_z_combo.setMaximumWidth(180) # MODIFIED
        main_control_form_layout.addRow("Re(Z):", self.real_z_combo)

        self.imag_z_combo = QComboBox(MainWindow)
        self.imag_z_combo.setToolTip("Колонка с мнимой частью импеданса Im(Z).\nПрименяется ко всем файлам.\nЕсли выбрана только эта колонка (без Re(Z)), будет построен график Im(Z).\nЕсли выбраны и Re(Z) и Im(Z), будет построен график |Z|.")
        self.imag_z_combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.imag_z_combo.setMinimumContentsLength(8)
        self.imag_z_combo.setMaximumWidth(180) # MODIFIED
        main_control_form_layout.addRow("Im(Z):", self.imag_z_combo)

        separator_label_proc = QLabel("Параметры обработки (для всех файлов):")
        separator_label_proc.setStyleSheet("font-weight: bold; margin-top: 4px; margin-bottom: 0px;") # MODIFIED
        main_control_form_layout.addRow(separator_label_proc)

        self.grid_res_spinbox = QSpinBox(MainWindow)
        self.grid_res_spinbox.setRange(30, 1000)
        self.grid_res_spinbox.setValue(DEFAULT_PARAMS['grid_res'])
        self.grid_res_spinbox.setToolTip("Разрешение сетки (N x N) для интерполяции.\nБольше = детальнее, но медленнее.")
        self.grid_res_spinbox.setMaximumWidth(100) # MODIFIED
        main_control_form_layout.addRow("Разрешение сетки:", self.grid_res_spinbox)

        self.outlier_k_spinbox = QSpinBox(MainWindow)
        self.outlier_k_spinbox.setRange(0, 100)
        self.outlier_k_spinbox.setValue(DEFAULT_PARAMS['outlier_k'])
        self.outlier_k_spinbox.setToolTip("Количество соседей (K) для KDTree (выбросы).\n0 = выключить удаление выбросов.")
        self.outlier_k_spinbox.setMaximumWidth(100) # MODIFIED
        main_control_form_layout.addRow("K соседей (выбросы):", self.outlier_k_spinbox)

        self.outlier_std_spinbox = QDoubleSpinBox(MainWindow)
        self.outlier_std_spinbox.setRange(0.0, 10.0); self.outlier_std_spinbox.setSingleStep(0.1)
        self.outlier_std_spinbox.setValue(DEFAULT_PARAMS['outlier_std'])
        self.outlier_std_spinbox.setToolTip("Множитель Std для выбросов.\nМеньше = агрессивнее удаление. 0 = выключить.")
        self.outlier_std_spinbox.setMaximumWidth(100) # MODIFIED
        main_control_form_layout.addRow("Множитель Std (выбросы):", self.outlier_std_spinbox)

        self.smoothing_sigma_spinbox = QDoubleSpinBox(MainWindow)
        self.smoothing_sigma_spinbox.setRange(0.0, 20.0); self.smoothing_sigma_spinbox.setSingleStep(0.1)
        self.smoothing_sigma_spinbox.setValue(DEFAULT_PARAMS['smoothing_sigma'])
        self.smoothing_sigma_spinbox.setToolTip("Сигма для Гауссова фильтра сглаживания.\nБольше = сильнее сглаживание. 0 = выкл.")
        self.smoothing_sigma_spinbox.setMaximumWidth(100) # MODIFIED
        main_control_form_layout.addRow("Сигма сглаживания:", self.smoothing_sigma_spinbox)

        # MODIFIED: Old reset_processing_button and its row are removed

        separator_label_plot_params = QLabel("Параметры отображения (для всех графиков):")
        separator_label_plot_params.setStyleSheet("font-weight: bold; margin-top: 4px; margin-bottom: 0px;") # MODIFIED
        main_control_form_layout.addRow(separator_label_plot_params)

        self.cmap_combo = QComboBox(MainWindow)
        try:
            cmaps = sorted([name for name in plt.colormaps() if not name.endswith("_r")])
        except Exception as e_cmaps:
             log.warning(f"Не удалось получить список colormaps: {e_cmaps}. Используется стандартный список.")
             cmaps = ['viridis', 'plasma', 'inferno', 'magma', 'cividis', 'jet', 'turbo', 'coolwarm', 'RdYlBu']
        self.cmap_combo.addItems(cmaps)
        default_cmap = DEFAULT_PARAMS['cmap']
        if default_cmap in cmaps: self.cmap_combo.setCurrentText(default_cmap)
        elif cmaps: self.cmap_combo.setCurrentIndex(0)
        self.cmap_combo.setToolTip("Цветовая карта для отображения Z-значения.\nОбщая нормализация для всех графиков.")
        self.cmap_combo.setMaximumWidth(180) # MODIFIED
        main_control_form_layout.addRow("Цветовая карта:", self.cmap_combo)

        self.plot_stride_spinbox = QSpinBox(MainWindow)
        self.plot_stride_spinbox.setRange(1, 50)
        self.plot_stride_spinbox.setValue(DEFAULT_PARAMS['plot_stride'])
        self.plot_stride_spinbox.setToolTip("Шаг отрисовки полигонов (stride).\n1 = макс. детализация (медленнее).")
        self.plot_stride_spinbox.setMaximumWidth(100) # MODIFIED
        main_control_form_layout.addRow("Шаг отрисовки:", self.plot_stride_spinbox)

        # MODIFIED: Old reset_plot_button and its row are removed

        # MODIFIED: Add new single reset button
        self.reset_all_params_button = QPushButton(MainWindow) # Parent set to MainWindow
        self.reset_all_params_button.setIcon(icon_reset)
        self.reset_all_params_button.setToolTip("Сбросить все параметры обработки и отображения к значениям по умолчанию.")
        self.reset_all_params_button.setObjectName("reset_all_params_button")
        # To apply the compact style similar to old reset buttons, you would add a QSS rule for
        # #reset_all_params_button in styles.py or apply an inline stylesheet here.
        # Example inline style for compact reset button:
        # self.reset_all_params_button.setStyleSheet(
        # "QPushButton { background-color: #555555; color: #DDDDDD; padding: 4px 10px; min-height: 18px; font-size: 9pt; }"
        # "QPushButton:hover { background-color: #656565; }"
        # "QPushButton:pressed { background-color: #454545; }"
        # )

        reset_all_button_layout = QHBoxLayout()
        reset_all_button_layout.addWidget(self.reset_all_params_button)
        reset_all_button_layout.addStretch() # Aligns button to the left
        main_control_form_layout.addRow("Сброс:", reset_all_button_layout)


        self.plot_button = QPushButton(" Построить график(и)", MainWindow)
        self.plot_button.setIcon(icon_plot)
        self.plot_button.setToolTip("Запустить обработку и построение 3D графика(ов).")

        self.save_plot_button = QPushButton(" Сохранить график", MainWindow)
        self.save_plot_button.setIcon(icon_save_plot)
        self.save_plot_button.setObjectName("save_plot_button")
        self.save_plot_button.setToolTip("Сохранить текущий график в файл (PNG, JPG, PDF, SVG).")

        self.compare_button = QPushButton(" Сравнить 2 набора", MainWindow)
        self.compare_button.setIcon(icon_compare)
        self.compare_button.setObjectName("compare_button")
        self.compare_button.setToolTip("Сравнить первые два загруженных набора данных и рассчитать метрики отклонений.")

        self.plot_abs_diff_button = QPushButton(" График абс. разницы", MainWindow)
        self.plot_abs_diff_button.setIcon(icon_plot_diff)
        self.plot_abs_diff_button.setObjectName("plot_abs_diff_button")
        self.plot_abs_diff_button.setToolTip("Построить 3D-график абсолютной разницы между двумя наборами.")

        self.plot_perc_diff_button = QPushButton(" График % отклонения", MainWindow)
        self.plot_perc_diff_button.setIcon(icon_plot_diff)
        self.plot_perc_diff_button.setObjectName("plot_perc_diff_button")
        self.plot_perc_diff_button.setToolTip("Построить 3D-график процентного отклонения между двумя наборами.")

        separator_label_compare = QLabel("Сравнение (первые 2 набора):")
        separator_label_compare.setStyleSheet("font-weight: bold; margin-top: 4px; margin-bottom: 0px;") # MODIFIED
        main_control_form_layout.addRow(separator_label_compare)

        main_control_form_layout.addRow("Операция:", self.compare_button)

        diff_plot_buttons_layout_merged = QHBoxLayout()
        diff_plot_buttons_layout_merged.setSpacing(6)
        diff_plot_buttons_layout_merged.addWidget(self.plot_abs_diff_button)
        diff_plot_buttons_layout_merged.addWidget(self.plot_perc_diff_button)
        main_control_form_layout.addRow("Графики разницы:", diff_plot_buttons_layout_merged)


        control_layout_main_vertical = QVBoxLayout()
        control_layout_main_vertical.setContentsMargins(6, 5, 6, 5) # MODIFIED: Further reduced margins
        control_layout_main_vertical.setSpacing(4) # MODIFIED: Further reduced spacing

        control_layout_main_vertical.addWidget(self.file_label)
        control_layout_main_vertical.addWidget(self.load_button)
        control_layout_main_vertical.addLayout(main_control_form_layout)

        action_buttons_layout = QHBoxLayout()
        action_buttons_layout.setSpacing(6) 
        action_buttons_layout.addWidget(self.plot_button)
        action_buttons_layout.addWidget(self.save_plot_button)
        control_layout_main_vertical.addLayout(action_buttons_layout)


        self.control_widget = QWidget(MainWindow)
        self.control_widget.setLayout(control_layout_main_vertical)

        self.plot_widget = QWidget(MainWindow)
        self.figure = Figure(figsize=(7, 6), dpi=100)
        try:
            self.figure.set_layout_engine('constrained')
        except Exception as e_layout:
            log.warning(f"Не удалось установить 'constrained' layout engine: {e_layout}. Используется стандартный.")
        self.canvas = FigureCanvas(self.figure)
        self.toolbar = NavigationToolbar(self.canvas, self.plot_widget)
        self.toolbar.setObjectName("matplotlibToolbar")
        try:
            self.ax = self.figure.add_subplot(111, projection='3d')
        except Exception as e_subplot:
            log.error(f"Критическая ошибка при создании 3D subplot: {e_subplot}. Графики не будут отображаться.")
            self.ax = self.figure.add_subplot(111)
            QMessageBox.critical(MainWindow, "Ошибка 3D Графики",
                                 f"Не удалось инициализировать 3D-оси Matplotlib: {e_subplot}\n"
                                 "Пожалуйста, проверьте вашу установку Matplotlib.")

        plot_area_layout = QVBoxLayout(self.plot_widget)
        plot_area_layout.setContentsMargins(0, 5, 5, 5)
        plot_area_layout.setSpacing(2)
        plot_area_layout.addWidget(self.toolbar)
        plot_area_layout.addWidget(self.canvas)
        self.plot_widget.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

        self.splitter = QSplitter(Qt.Orientation.Horizontal, MainWindow)
        self.splitter.addWidget(self.control_widget)
        self.splitter.addWidget(self.plot_widget)
        self.splitter.setStretchFactor(0, 0) # Control panel should not stretch initially
        self.splitter.setStretchFactor(1, 1) # Plot area should stretch
        self.splitter.setCollapsible(0, False)
        self.splitter.setCollapsible(1, False)
        self.splitter.setHandleWidth(6)
        MainWindow.setCentralWidget(self.splitter)

        self.statusBar = QStatusBar(MainWindow)
        MainWindow.setStatusBar(self.statusBar)
        self.statusLabel = QLabel("Готово", self.statusBar)
        self.statusBar.addWidget(self.statusLabel, 1) # Make statusLabel stretch
        self.progressBar = QProgressBar(self.statusBar)
        self.progressBar.setMaximumSize(250, 18)
        self.progressBar.setMinimumSize(150, 18)
        self.progressBar.setRange(0, 100)
        self.progressBar.setValue(0)
        self.progressBar.setTextVisible(True)
        self.progressBar.setVisible(False)
        self.statusBar.addPermanentWidget(self.progressBar)

        self.menubar = MainWindow.menuBar()
        self.menuFile = self.menubar.addMenu("&Файл")

        self.actionSaveSettings = QAction(icon_save_settings,"Сохранить настройки", MainWindow)
        self.actionSaveSettings.setToolTip("Сохранить текущие параметры в файл (.json).")
        self.actionSaveSettings.setShortcut("Ctrl+S")
        self.actionLoadSettings = QAction(icon_load_settings,"Загрузить настройки", MainWindow)
        self.actionLoadSettings.setToolTip("Загрузить параметры из файла (.json).")
        self.actionLoadSettings.setShortcut("Ctrl+O")
        self.actionExit = QAction("Выход", MainWindow)
        self.actionExit.setToolTip("Закрыть приложение.")
        self.actionExit.setShortcut("Ctrl+Q")

        self.menuFile.addAction(self.actionSaveSettings)
        self.menuFile.addAction(self.actionLoadSettings)
        self.menuFile.addSeparator()
        self.menuFile.addAction(self.actionExit)

        # Set object names for style sheets and easier access if needed
        self.x_combo.setObjectName("x_combo")
        self.y_combo.setObjectName("y_combo")
        self.real_z_combo.setObjectName("real_z_combo")
        self.imag_z_combo.setObjectName("imag_z_combo")
        self.grid_res_spinbox.setObjectName("grid_res_spinbox")
        self.outlier_k_spinbox.setObjectName("outlier_k_spinbox")
        self.outlier_std_spinbox.setObjectName("outlier_std_spinbox")
        self.smoothing_sigma_spinbox.setObjectName("smoothing_sigma_spinbox")
        self.cmap_combo.setObjectName("cmap_combo")
        self.plot_stride_spinbox.setObjectName("plot_stride_spinbox")
        # self.reset_processing_button.setObjectName("reset_processing_button") # Removed
        # self.reset_plot_button.setObjectName("reset_plot_button") # Removed
        self.plot_button.setObjectName("plot_button")
        # Note: compare_button, plot_abs_diff_button, plot_perc_diff_button already have objectName set