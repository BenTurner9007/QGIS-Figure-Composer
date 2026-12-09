import os

from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFileDialog, QFormLayout,
    QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPushButton, QSpinBox, QVBoxLayout,
)
from qgis.core import Qgis, QgsMapLayerProxyModel, QgsProject, QgsSettings
from qgis.gui import QgsMapLayerComboBox

from . import basemaps, counties, templates
from .layout_builder import FigureSettings, build_figure

BROWSE = "__browse__"
LAST_TEMPLATE_KEY = "figure1_composer/last_template"
BASEMAP_KEY = "figure1_composer/fig1_basemap"

try:
    POLYGON_FILTER = Qgis.LayerFilter.PolygonLayer
except AttributeError:  # QGIS < 3.34
    POLYGON_FILTER = QgsMapLayerProxyModel.PolygonLayer


class Figure1Dialog(QDialog):
    def __init__(self, iface, parent=None):
        super().__init__(parent)
        self.iface = iface
        self.setWindowTitle("Figure Composer – Figure 1: site location")
        self.setMinimumWidth(460)

        form = QFormLayout()

        self.site_combo = QgsMapLayerComboBox()
        self.site_combo.setFilters(POLYGON_FILTER)
        # hide the plugin's own layers (counties, generated figure layers)
        self.site_combo.setExceptedLayerList([
            lyr for lyr in QgsProject.instance().mapLayers().values() if lyr.customProperty(counties.ROLE_KEY)
        ])
        form.addRow("Site boundary layer", self.site_combo)

        self.selected_only = QCheckBox("Use selected features only")
        form.addRow("", self.selected_only)

        self.site_name = QLineEdit()
        self.site_name.setPlaceholderText("e.g. Land off High Street, Anytown")
        form.addRow("Site name", self.site_name)

        self.title = QLineEdit("Figure 1: Site location")
        form.addRow("Figure title", self.title)

        self.template = QComboBox()
        self.template.setToolTip(templates.__doc__.split("\n", 2)[2])
        self.template.addItem("None – built-in layout", "")
        for name, path in templates.find_templates():
            self.template.addItem(name, path)
            self.template.setItemData(self.template.count() - 1, path, Qt.ItemDataRole.ToolTipRole)
        self.template.addItem("Browse for a .qpt template…", BROWSE)
        last = QgsSettings().value(LAST_TEMPLATE_KEY, "")
        if last and os.path.exists(last):
            self._select_template(last)
        self._template_index = self.template.currentIndex()
        self.template.activated.connect(self._template_activated)
        form.addRow("Layout template", self.template)

        self.page_size = QComboBox()
        self.page_size.addItems(["A4", "A3"])
        self.orientation = QComboBox()
        self.orientation.addItems(["Landscape", "Portrait"])
        page_row = QHBoxLayout()
        page_row.addWidget(self.page_size)
        page_row.addWidget(self.orientation)
        form.addRow("Page", page_row)

        self.margin = QSpinBox()
        self.margin.setRange(0, 1000)
        self.margin.setValue(60)
        self.margin.setSuffix(" %")
        self.margin.setToolTip("Space around the site boundary in map A, as a % of the site's size.")
        form.addRow("Site map padding", self.margin)

        self.basemap = QComboBox()
        for key, spec in basemaps.BASEMAPS.items():
            self.basemap.addItem(spec[0], key)
        idx = self.basemap.findData(QgsSettings().value(BASEMAP_KEY, "osm"))
        self.basemap.setCurrentIndex(max(idx, 0))
        self.basemap.setToolTip("Background mapping for the site map (A). The credits follow this choice.")
        form.addRow("Site map background", self.basemap)

        self.osm_on_county = QCheckBox("Show the background mapping behind the county map (B) too")
        form.addRow("", self.osm_on_county)

        self.resolution = QComboBox()
        for code, label in counties.RESOLUTIONS.items():
            self.resolution.addItem(label, code)
        self.load_btn = QPushButton("Load / reload counties")
        self.load_btn.clicked.connect(self.load_counties)
        res_row = QHBoxLayout()
        res_row.addWidget(self.resolution, 1)
        res_row.addWidget(self.load_btn)
        form.addRow("County boundaries", res_row)

        self.status = QLabel()
        self.status.setWordWrap(True)
        form.addRow("", self.status)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText("Create layout")
        buttons.accepted.connect(self.create_layout)
        buttons.rejected.connect(self.reject)

        root = QVBoxLayout(self)
        root.addLayout(form)
        root.addWidget(buttons)

        self.site_combo.layerChanged.connect(self._layer_changed)
        self._layer_changed(self.site_combo.currentLayer())
        self._update_page_controls()
        self._refresh_status()

    def _select_template(self, path):
        idx = self.template.findData(path)
        if idx < 0:
            idx = self.template.count() - 1  # insert before "Browse…"
            self.template.insertItem(idx, os.path.splitext(os.path.basename(path))[0], path)
            self.template.setItemData(idx, path, Qt.ItemDataRole.ToolTipRole)
        self.template.setCurrentIndex(idx)

    def _template_activated(self, index):
        if self.template.itemData(index) == BROWSE:
            path, _ = QFileDialog.getOpenFileName(self, "Choose a layout template", "",
                                                  "QGIS layout templates (*.qpt)")
            if path:
                self._select_template(path)
            else:
                self.template.setCurrentIndex(self._template_index)
        self._template_index = self.template.currentIndex()
        self._update_page_controls()

    def _update_page_controls(self):
        # a template brings its own page size and orientation
        use_page = not self.template.currentData()
        self.page_size.setEnabled(use_page)
        self.orientation.setEnabled(use_page)

    def _layer_changed(self, layer):
        if layer is None:
            return
        self.selected_only.setChecked(layer.selectedFeatureCount() > 0)
        if not self.site_name.text():
            self.site_name.setPlaceholderText(layer.name())

    def _refresh_status(self):
        layer = counties.find_counties_layer()
        if layer:
            self.status.setText(f"✔ Counties layer in project: “{layer.name()}” ({layer.featureCount()} features)")
        else:
            self.status.setText("Counties will be downloaded from the ONS Open Geography Portal when you create the layout.")

    def _with_busy_cursor(self, fn, *args, **kwargs):
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            return fn(*args, **kwargs)
        finally:
            QApplication.restoreOverrideCursor()

    def load_counties(self):
        self.status.setText("Downloading county boundaries from ONS…")
        QApplication.processEvents()
        try:
            self._with_busy_cursor(counties.ensure_counties_layer,
                                   resolution=self.resolution.currentData(), force_reload=True)
        except Exception as e:
            QMessageBox.critical(self, "Figure Composer", f"Could not download county boundaries:\n{e}")
        self._refresh_status()

    def create_layout(self):
        layer = self.site_combo.currentLayer()
        if layer is None:
            QMessageBox.warning(self, "Figure Composer", "Choose a site boundary polygon layer first.")
            return

        settings = FigureSettings(
            site_layer=layer,
            selected_only=self.selected_only.isChecked(),
            site_name=self.site_name.text().strip() or layer.name(),
            title=self.title.text().strip(),
            page_size=self.page_size.currentText(),
            landscape=self.orientation.currentText() == "Landscape",
            margin_pct=self.margin.value(),
            osm_on_county_map=self.osm_on_county.isChecked(),
            basemap=self.basemap.currentData(),
            resolution=self.resolution.currentData(),
            template_path=self.template.currentData() or "",
        )
        QgsSettings().setValue(LAST_TEMPLATE_KEY, settings.template_path)
        QgsSettings().setValue(BASEMAP_KEY, settings.basemap)
        try:
            self.status.setText("Building layout…")
            QApplication.processEvents()
            layout, warnings = self._with_busy_cursor(build_figure, settings)
        except Exception as e:
            QMessageBox.critical(self, "Figure Composer", f"Could not build the layout:\n{e}")
            self._refresh_status()
            return

        for w in warnings:
            self.iface.messageBar().pushMessage("Figure Composer", w, Qgis.MessageLevel.Warning, 10)
        self.iface.openLayoutDesigner(layout)
        self.accept()
