from qgis.core import Qgis, QgsMessageLog
from qgis.gui import QgsDockWidget
from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtWidgets import QPushButton

from .checks import run_all
from .i18n import tr
from .settings_tab import ChecksWidget

TAG = "Weather Forecast"


class MissingPackagesPlugin:
    """Stands in for the plugin when its Python packages are missing or too old: says which and how."""

    def __init__(self, iface, missing: list[str], help_url: str):
        self.iface = iface
        self.dock = None
        self.button = None
        self.message_widget = None
        self.message = tr(
            "Weather Forecast needs extra Python packages, missing or too old: {packages}. Install or "
            'upgrade them with the qpip plugin or with pip, see <a href="{url}">the installation guide</a>.'
        ).format(packages=", ".join(missing), url=help_url)

    def initGui(self) -> None:
        QgsMessageLog.logMessage(self.message, TAG, Qgis.MessageLevel.Warning)
        widget = self.iface.messageBar().createMessage(TAG, self.message)
        self.button = QPushButton(tr("Show requirements"))
        self.button.clicked.connect(self._show_requirements)
        widget.layout().addWidget(self.button)
        self.message_widget = widget
        self.iface.messageBar().pushWidget(widget, Qgis.MessageLevel.Warning, 0)

    def _show_requirements(self) -> None:
        if self.dock is None:
            self.dock = QgsDockWidget(tr("Weather forecast requirements"))
            self.dock.setObjectName("WxForecastRequirementsDock")
            self.dock.setWidget(ChecksWidget(run_all()))
            self.iface.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, self.dock)
        self.dock.show()

    def unload(self) -> None:
        if self.message_widget is not None:
            self.iface.messageBar().popWidget(self.message_widget)
            self.message_widget = None
        if self.dock is not None:
            self.iface.removeDockWidget(self.dock)
            self.dock.deleteLater()
            self.dock = None
