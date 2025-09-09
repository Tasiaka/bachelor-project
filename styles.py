# Пример таблицы стилей QSS для приложения.
# Ejemplo de hoja de estilos QSS para la aplicación.
MODERN_STYLE_SHEET = """
/*
Общий стиль виджетов. Шрифт наследуется.
Estilo general de los widgets. La fuente se hereda.
*/
QWidget {
    font-family: "Segoe UI", Frutiger, "Frutiger Linotype", "Dejavu Sans", "Helvetica Neue", Arial, sans-serif;
    font-size: 10pt;
}

/*
Стили для полей ввода: рамка, скругление, отступы.
Estilos para campos de entrada: borde, redondeo, relleno.
*/
QComboBox, QSpinBox, QDoubleSpinBox, QTextEdit, QLineEdit {
    border: 1px solid #505050; /* Тонкая серая рамка. / Borde gris fino. */
    border-radius: 4px;
    padding: 4px 6px;
}
/*
Выделение рамки при наведении и фокусе для полей ввода.
Resaltado del borde al pasar el mouse y enfocar para campos de entrada.
*/
QComboBox:hover, QSpinBox:hover, QDoubleSpinBox:hover, QTextEdit:hover, QLineEdit:hover,
QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus, QTextEdit:focus, QLineEdit:focus {
    border: 1px solid #007ACC; /* Синяя рамка. / Borde azul. */
}


/*
Стилизация выпадающего списка (QComboBox).
Estilización del menú desplegable (QComboBox).
*/
QComboBox::drop-down {
    border: none; /* Без рамки у стрелки. / Sin borde en la flecha. */
    padding-right: 5px;
    width: 20px;
}
QComboBox::down-arrow {
    /* Можно использовать SVG иконку или стандартную. */
    /* Se puede usar un icono SVG o el estándar. */
}
QComboBox QAbstractItemView { /* Стилизация самого выпадающего списка. / Estilización de la lista desplegable en sí. */
    border: 1px solid #505050;
    outline: 0px; /* Без рамки фокуса у списка. / Sin borde de enfoque en la lista. */
    selection-background-color: #007ACC; /* Цвет выделения элемента. / Color de resaltado del elemento. */
    selection-color: white; /* Цвет текста выделенного элемента. / Color del texto del elemento resaltado. */
}

/*
Стилизация кнопок изменения значения (QSpinBox).
Estilización de los botones de cambio de valor (QSpinBox).
*/
QSpinBox::up-button, QDoubleSpinBox::up-button,
QSpinBox::down-button, QDoubleSpinBox::down-button {
    subcontrol-origin: border;
    width: 18px;
    border: none; /* Без рамок у кнопок. / Sin bordes en los botones. */
    background-color: transparent;
    padding: 2px;
}
QSpinBox::up-button:hover, QDoubleSpinBox::up-button:hover,
QSpinBox::down-button:hover, QDoubleSpinBox::down-button:hover {
    background-color: rgba(128, 128, 128, 0.2); /* Легкое выделение при наведении. / Ligero resaltado al pasar el mouse. */
}
QSpinBox::up-arrow, QDoubleSpinBox::up-arrow {
    width: 10px; height: 10px;
}
QSpinBox::down-arrow, QDoubleSpinBox::down-arrow {
    width: 10px; height: 10px;
}


/*
Стилизация групповых контейнеров (QGroupBox).
Estilización de contenedores de grupo (QGroupBox).
*/
QGroupBox {
    border: 1px solid #505050; /* Рамка группы. / Borde del grupo. */
    border-radius: 6px;
    margin-top: 15px; /* Отступ сверху для заголовка. / Margen superior para el título. */
    padding: 15px 10px 10px 10px; /* Внутренние отступы. / Relleno interno. */
}
QGroupBox::title {
    subcontrol-origin: margin;
    subcontrol-position: top left; /* Заголовок слева. / Título a la izquierda. */
    padding: 0px 8px; /* Отступы вокруг текста заголовка. / Relleno alrededor del texto del título. */
    margin-left: 10px; /* Отступ слева от края группы. / Margen izquierdo desde el borde del grupo. */
    font-weight: bold;
}

/*
Стилизация кнопок (QPushButton).
Estilización de botones (QPushButton).
*/
QPushButton {
    background-color: #007ACC; /* Синий акцент. / Acento azul. */
    color: white;
    border: none;
    border-radius: 4px;
    padding: 8px 16px; /* Отступы внутри кнопки. / Relleno dentro del botón. */
    min-height: 20px; /* Минимальная высота. / Altura mínima. */
}
QPushButton:hover {
    background-color: #008AE6; /* Светлее при наведении. / Más claro al pasar el mouse. */
}
QPushButton:pressed {
    background-color: #006BB2; /* Темнее при нажатии. / Más oscuro al presionar. */
}
QPushButton:disabled {
    background-color: #555555; /* Серый для неактивных кнопок. / Gris para botones inactivos. */
    color: #888888; /* Тусклый текст для неактивных кнопок. / Texto tenue para botones inactivos. */
}

/*
Стили для кнопок сброса (менее акцентные).
Estilos para botones de reinicio (menos acentuados).
*/
QPushButton#reset_processing_button, QPushButton#reset_plot_button {
    background-color: #555555; /* Темно-серый фон. / Fondo gris oscuro. */
    color: #DDDDDD;
    padding: 4px 10px; /* Уменьшенные отступы. / Relleno reducido. */
    min-height: 18px;
    font-size: 9pt; /* Меньший шрифт. / Fuente más pequeña. */
}
QPushButton#reset_processing_button:hover, QPushButton#reset_plot_button:hover {
     background-color: #656565;
}
QPushButton#reset_processing_button:pressed, QPushButton#reset_plot_button:pressed {
     background-color: #454545;
}

/*
Стилизация меток (QLabel).
Estilización de etiquetas (QLabel).
*/
QLabel {
    padding-bottom: 2px; /* Небольшой отступ снизу. / Pequeño relleno inferior. */
}
QLabel#file_label { /* Метка для отображения имени файла. / Etiqueta para mostrar el nombre del archivo. */
    font-style: italic;
    color: #80BFFF; /* Светло-синий. / Azul claro. */
    padding-bottom: 5px;
}

/*
Стилизация статус-бара (QStatusBar).
Estilización de la barra de estado (QStatusBar).
*/
QStatusBar {
    border-top: 1px solid #505050; /* Разделитель сверху. / Separador superior. */
    font-size: 9pt;
}
QStatusBar QLabel { padding: 0 5px; } /* Отступы для текста в статус-баре. / Relleno para el texto en la barra de estado. */

/*
Стилизация прогресс-бара (QProgressBar).
Estilización de la barra de progreso (QProgressBar).
*/
QProgressBar {
    border: 1px solid #505050;
    border-radius: 4px;
    text-align: center; /* Текст по центру. / Texto centrado. */
    height: 18px;
    font-size: 9pt;
}
QProgressBar::chunk { /* Заполненная часть прогресс-бара. / Parte llena de la barra de progreso. */
    background-color: #007ACC; /* Синий цвет заполнения. / Color de relleno azul. */
    border-radius: 3px; /* Скругление внутри. / Redondeo interno. */
    margin: 1px; /* Отступ от рамки. / Margen desde el borde. */
}

/*
Стилизация всплывающих подсказок (QToolTip).
Estilización de la información sobre herramientas (QToolTip).
*/
QToolTip {
    background-color: #1E1E1E; /* Темный фон. / Fondo oscuro. */
    color: #E0E0E0; /* Светлый текст. / Texto claro. */
    border: 1px solid #606060; /* Серая рамка. / Borde gris. */
    padding: 6px;
    border-radius: 4px;
    opacity: 240; /* Небольшая прозрачность (0-255). / Ligera transparencia (0-255). */
}

/*
Стилизация панели инструментов Matplotlib.
Estilización de la barra de herramientas de Matplotlib.
*/
#matplotlibToolbar {
     border: none;
     padding: 2px;
     background-color: transparent; /* Прозрачный фон. / Fondo transparente. */
}
/*
Кнопки на панели инструментов Matplotlib.
Botones en la barra de herramientas de Matplotlib.
*/
#matplotlibToolbar QPushButton {
    border-radius: 3px;
    padding: 5px;
    background-color: transparent;
    border: 1px solid transparent; /* Без рамки по умолчанию. / Sin borde por defecto. */
    margin: 1px;
}
#matplotlibToolbar QPushButton:hover {
    background-color: rgba(128, 128, 128, 0.2); /* Полупрозрачный фон при наведении. / Fondo semitransparente al pasar el mouse. */
    border: 1px solid #606060; /* Рамка при наведении. / Borde al pasar el mouse. */
}
#matplotlibToolbar QPushButton:pressed {
    background-color: rgba(128, 128, 128, 0.4); /* Темнее при нажатии. / Más oscuro al presionar. */
}
#matplotlibToolbar QPushButton:checked { /* Для активных кнопок (зум, панорама). / Para botones activos (zoom, panorámica). */
    background-color: #007ACC; /* Синий фон для активной кнопки. / Fondo azul para botón activo. */
    border: 1px solid #007ACC;
}
#matplotlibToolbar QPushButton:checked:hover {
    background-color: #008AE6; /* Светлее при наведении на активную кнопку. / Más claro al pasar el mouse sobre un botón activo. */
    border: 1px solid #008AE6;
}

/*
Стилизация чекбокса (QCheckBox).
Estilización de la casilla de verificación (QCheckBox).
*/
QCheckBox {
    spacing: 8px; /* Расстояние между индикатором и текстом. / Espacio entre el indicador y el texto. */
}
QCheckBox::indicator {
    width: 16px; /* Размер индикатора. / Tamaño del indicador. */
    height: 16px;
}
/* QCheckBox::indicator:unchecked {} */ /* Стили для невыбранного состояния (обычно наследуются). / Estilos para estado no seleccionado (generalmente heredados). */
/* QCheckBox::indicator:checked {} */ /* Стили для выбранного состояния. / Estilos para estado seleccionado. */


/*
Стилизация разделителя (QSplitter).
Estilización del divisor (QSplitter).
*/
QSplitter::handle {
    background-color: #404040; /* Цвет ручки разделителя. / Color del mango del divisor. */
    height: 6px; /* Толщина горизонтальной ручки. / Grosor del mango horizontal. */
    width: 6px; /* Толщина вертикальной ручки. / Grosor del mango vertical. */
    margin: 1px 0;
    border-radius: 3px;
}
QSplitter::handle:horizontal {
    width: 6px;
}
QSplitter::handle:vertical {
    height: 6px;
}
QSplitter::handle:hover {
    background-color: #007ACC; /* Выделение ручки при наведении. / Resaltado del mango al pasar el mouse. */
}
QSplitter::handle:pressed {
    background-color: #006BB2;
}
"""