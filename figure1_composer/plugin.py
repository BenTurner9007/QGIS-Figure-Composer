import os

from qgis.PyQt.QtGui import QIcon
from qgis.PyQt.QtWidgets import QMessageBox

try:
    from qgis.PyQt.QtGui import QAction  # Qt6 / QGIS 4
except ImportError:
    from qgis.PyQt.QtWidgets import QAction
from qgis.core import Qgis

from . import counties
from .dialog import Figure1Dialog
from .trench_dialog import TrenchFiguresDialog

MENU = "&Figure 1 Composer"


class Figure1ComposerPlugin:
    def __init__(self, iface):
        self.iface = iface
        self.actions = []

    def initGui(self):
        icon = QIcon(os.path.join(os.path.dirname(__file__), "icon.svg"))

        compose = QAction(icon, "Compose Figure 1 (site location)…", self.iface.mainWindow())
        compose.triggered.connect(self.run_dialog)
        self.iface.addPluginToMenu(MENU, compose)
        self.iface.addToolBarIcon(compose)

        trenches = QAction(icon, "Compose trench figures (one per trench)…", self.iface.mainWindow())
        trenches.triggered.connect(self.run_trench_dialog)
        self.iface.addPluginToMenu(MENU, trenches)

        load = QAction("Load UK county boundaries (scratch layer)", self.iface.mainWindow())
        load.triggered.connect(self.load_counties)
        self.iface.addPluginToMenu(MENU, load)

        self.actions = [compose, trenches, load]

    def unload(self):
        for action in self.actions:
            self.iface.removePluginMenu(MENU, action)
            self.iface.removeToolBarIcon(action)
        self.actions = []

    def run_dialog(self):
        dlg = Figure1Dialog(self.iface, self.iface.mainWindow())
        dlg.exec()

    def run_trench_dialog(self):
        dlg = TrenchFiguresDialog(self.iface, self.iface.mainWindow())
        dlg.exec()

    def load_counties(self):
        try:
            layer = counties.ensure_counties_layer(force_reload=True)
        except Exception as e:  # network / service errors
            QMessageBox.critical(self.iface.mainWindow(), "Figure 1 Composer",
                                 f"Could not download county boundaries:\n{e}")
            return
        self.iface.messageBar().pushMessage(
            "Figure 1 Composer", f"Loaded {layer.featureCount()} UK counties / unitary authorities.",
            Qgis.MessageLevel.Success, 5)
