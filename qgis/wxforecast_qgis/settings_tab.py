import platform
from importlib.util import find_spec

from qgis.core import Qgis, QgsApplication, QgsSettings
from qgis.gui import QgsFileWidget
from qgis.PyQt.QtCore import QT_VERSION_STR, pyqtSignal
from qgis.PyQt.QtWidgets import (
    QComboBox,
    QFormLayout,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from .checks import Check, report
from .i18n import LANGUAGE_SETTING, tr

MODEL_SETTING = "wxforecast/default_model"
TROUBLESHOOTING_URL = (
    "https://github.com/julsbreakdown/qgis_plugin_weather_forecast/blob/master/qgis/README.md#troubleshooting"
)


def default_model(fallback: str) -> str:
    return QgsSettings().value(MODEL_SETTING, "", type=str) or fallback


def environment() -> dict[str, str]:
    from qgis import utils

    try:
        from osgeo import gdal

        gdal_version = gdal.__version__
    except ImportError:
        gdal_version = "not importable"
    qpip = "installed" if "a00_qpip" in utils.available_plugins else "not installed"
    if "a00_qpip" in utils.available_plugins and "a00_qpip" not in utils.plugins:
        qpip = "installed, not loaded"
    spec = find_spec("wxforecast")
    return {
        "QGIS": Qgis.version(),
        "Python": platform.python_version(),
        "GDAL": gdal_version,
        "Qt": QT_VERSION_STR,
        "qpip": qpip,
        "wxforecast": (spec.origin if spec and spec.origin else "not found"),
    }


def _hint(check: Check) -> str:
    if check.problem in ("missing", "too_old"):
        return tr("Install or upgrade it with the qpip plugin or with pip.")
    if check.problem == "gdal":
        return tr('See <a href="{url}">the troubleshooting guide</a>.').format(url=TROUBLESHOOTING_URL)
    return ""


class ChecksWidget(QWidget):
    def __init__(self, checks: list[Check]):
        super().__init__()
        self.checks = checks
        grid = QGridLayout()
        for row, check in enumerate(checks):
            icon = QLabel()
            theme = "mIconSuccess.svg" if check.ok else "mIconWarning.svg"
            icon.setPixmap(QgsApplication.getThemeIcon(theme).pixmap(16, 16))
            found = QLabel(check.found)
            found.setWordWrap(True)
            grid.addWidget(icon, row, 0)
            grid.addWidget(QLabel(check.name), row, 1)
            grid.addWidget(found, row, 2)
            hint = _hint(check)
            if hint:
                label = QLabel(hint)
                label.setWordWrap(True)
                label.setOpenExternalLinks(True)
                grid.addWidget(label, row, 3)
        self.copy_button = QPushButton(tr("Copy report"))
        self.copy_button.clicked.connect(self._copy)
        layout = QVBoxLayout(self)
        layout.addLayout(grid)
        layout.addWidget(self.copy_button)

    def _copy(self) -> None:
        QgsApplication.clipboard().setText(report(self.checks, environment()))


class SettingsTab(QWidget):
    default_model_changed = pyqtSignal(str)

    def __init__(self, checks: list[Check]):
        super().__init__()
        self.styles_widget = QgsFileWidget()
        self.styles_widget.setFilter("Styles (*.toml)")
        self.styles_widget.setToolTip(tr("Style override file (TOML); empty: the library defaults"))
        self.styles_button = QToolButton()
        self.styles_button.setIcon(QgsApplication.getThemeIcon("mActionRefresh.svg"))
        self.styles_button.setToolTip(tr("Reload styles and restyle the forecast layers"))
        styles_row = QHBoxLayout()
        styles_row.addWidget(self.styles_widget)
        styles_row.addWidget(self.styles_button)

        self.model_combo = QComboBox()
        self.model_combo.setEnabled(False)
        self.model_combo.setToolTip(tr("Model selected when the catalog loads"))
        self.model_combo.currentIndexChanged.connect(self._save_model)

        self.language_combo = QComboBox()
        self.language_combo.addItem(tr("Auto (QGIS language)"), "")
        self.language_combo.addItem("English", "en")
        self.language_combo.addItem("Français", "fr")
        saved = QgsSettings().value(LANGUAGE_SETTING, "", type=str)
        self.language_combo.setCurrentIndex(max(self.language_combo.findData(saved), 0))
        self.language_combo.currentIndexChanged.connect(self._save_language)
        note = QLabel(tr("Applies after a plugin reload or a QGIS restart"))
        note.setWordWrap(True)

        form = QFormLayout()
        form.addRow(tr("Styles"), styles_row)
        form.addRow(tr("Default model"), self.model_combo)
        form.addRow(tr("Language"), self.language_combo)
        form.addRow("", note)

        self.checks_widget = ChecksWidget(checks)
        box = QGroupBox(tr("Requirements"))
        QVBoxLayout(box).addWidget(self.checks_widget)

        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(box)
        layout.addStretch()

    def set_models(self, models: dict[str, str], fallback: str = "") -> None:
        self.model_combo.blockSignals(True)
        self.model_combo.clear()
        for model_id, title in models.items():
            self.model_combo.addItem(title, model_id)
        index = self.model_combo.findData(default_model(fallback))
        if index < 0:
            index = max(self.model_combo.findData(fallback), 0)
        self.model_combo.setCurrentIndex(index)
        self.model_combo.blockSignals(False)
        self.model_combo.setEnabled(bool(models))

    def _save_model(self) -> None:
        model_id = self.model_combo.currentData() or ""
        QgsSettings().setValue(MODEL_SETTING, model_id)
        if model_id:
            self.default_model_changed.emit(model_id)

    def _save_language(self) -> None:
        QgsSettings().setValue(LANGUAGE_SETTING, self.language_combo.currentData())
