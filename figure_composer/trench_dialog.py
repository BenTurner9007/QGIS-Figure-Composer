import glob
import os

from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFileDialog, QFormLayout,
    QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPushButton, QSpinBox, QVBoxLayout,
)
from qgis.core import Qgis, QgsProject, QgsSettings
from qgis.gui import QgsFieldComboBox, QgsMapLayerComboBox

from . import basemaps, counties, templates, trench_builder
from .dialog import POLYGON_FILTER
from .trench_builder import TrenchSettings, build_trench_figures

TITLE = "Trench Figures"
BROWSE = "__browse__"
LAST_TEMPLATE_KEY = "figure1_composer/last_trench_template"
LAST_EXPORT_KEY = "figure1_composer/last_trench_export"
MAIN_BASEMAP_KEY = "figure1_composer/trench_main_basemap"
MINI_BASEMAP_KEY = "figure1_composer/trench_mini_basemap"

SCALES = [("Standard scale (1:100, 1:200 …)", -1), ("Fit trench exactly", 0)] + [
    (f"1:{s}", s) for s in (50, 100, 200, 250, 500, 1000)]


def trench_templates():
    """[(name, path)] of the trench templates shipped in templates/trench/."""
    folder = os.path.join(templates.PLUGIN_TEMPLATES, "trench")
    return [(os.path.splitext(os.path.basename(p))[0], p)
            for p in sorted(glob.glob(os.path.join(folder, "*.qpt")))]


DEFAULT_TEMPLATE = os.path.join(templates.PLUGIN_TEMPLATES, "trench", "Trench - A4 landscape.qpt")


class TrenchFiguresDialog(QDialog):
    def __init__(self, iface, parent=None):
        super().__init__(parent)
        self.iface = iface
        self.setWindowTitle(TITLE)
        self.setMinimumWidth(480)
        own_layers = [lyr for lyr in QgsProject.instance().mapLayers().values()
                      if lyr.customProperty(counties.ROLE_KEY)]

        form = QFormLayout()

        self.trench_combo = QgsMapLayerComboBox()
        self.trench_combo.setFilters(POLYGON_FILTER)
        self.trench_combo.setExceptedLayerList(own_layers)
        form.addRow("Trench layer", self.trench_combo)

        self.id_field = QgsFieldComboBox()
        self.id_field.setToolTip("Field holding the trench number or name. Figures follow its order.")
        form.addRow("Trench ID field", self.id_field)

        self.selected_only = QCheckBox("Selected trenches only")
        form.addRow("", self.selected_only)

        self.site_combo = QgsMapLayerComboBox()
        self.site_combo.setFilters(POLYGON_FILTER)
        self.site_combo.setAllowEmptyLayer(True)
        self.site_combo.setExceptedLayerList(own_layers)
        self.site_combo.setLayer(None)
        form.addRow("Site boundary layer", self.site_combo)

        self.site_name = QLineEdit()
        self.site_name.setPlaceholderText("e.g. Land off High Street, Anytown")
        form.addRow("Site name", self.site_name)

        self.start_number = QSpinBox()
        self.start_number.setRange(1, 999)
        self.start_number.setValue(2)
        self.start_number.setToolTip("Figure number of the first trench; each trench after it adds one.")
        form.addRow("First figure number", self.start_number)

        self.title_pattern = QLineEdit("Figure {n}: Trench {trench}")
        self.title_pattern.setToolTip("{n} = figure number, {trench} = trench ID, {site} = site name")
        form.addRow("Figure title", self.title_pattern)

        self.scale = QComboBox()
        for label, value in SCALES:
            self.scale.addItem(label, value)
        form.addRow("Main map scale", self.scale)

        self.margin = QSpinBox()
        self.margin.setRange(0, 1000)
        self.margin.setValue(30)
        self.margin.setSuffix(" %")
        self.margin.setToolTip("Space around the trench in the main map, as a % of the trench's size.")
        form.addRow("Trench padding", self.margin)

        self.visible_layers = QCheckBox("Show layers switched on in the Layers panel on the main map")
        self.visible_layers.setChecked(True)
        self.visible_layers.setToolTip("Every visible layer is drawn under the trenches and added to the key "
                                       "(vector layers only).")
        form.addRow("", self.visible_layers)

        settings = QgsSettings()
        self.main_basemap = self._basemap_combo(settings.value(MAIN_BASEMAP_KEY, "osm_grey"))
        form.addRow("Main map background", self.main_basemap)
        self.mini_basemap = self._basemap_combo(settings.value(MINI_BASEMAP_KEY, "osm"))
        form.addRow("Minimap background", self.mini_basemap)

        self.template = QComboBox()
        self.template.setToolTip(trench_builder.__doc__.split("Template conventions", 1)[1])
        self.template.addItem("None – built-in layout", "")
        for name, path in trench_templates() + templates.find_templates():
            self.template.addItem(name, path)
            self.template.setItemData(self.template.count() - 1, path, Qt.ItemDataRole.ToolTipRole)
        self.template.addItem("Browse for a .qpt template…", BROWSE)
        last = QgsSettings().value(LAST_TEMPLATE_KEY, None)
        if last is None and os.path.exists(DEFAULT_TEMPLATE):
            last = DEFAULT_TEMPLATE  # first run: the shipped template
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

        self.export = QCheckBox("Also export each figure as a PDF")
        self.export_folder = QLineEdit(QgsSettings().value(LAST_EXPORT_KEY, ""))
        self.export_folder.setEnabled(False)
        browse = QPushButton("…")
        browse.setEnabled(False)
        browse.clicked.connect(self._choose_folder)
        self.export.toggled.connect(self.export_folder.setEnabled)
        self.export.toggled.connect(browse.setEnabled)
        export_row = QHBoxLayout()
        export_row.addWidget(self.export_folder, 1)
        export_row.addWidget(browse)
        form.addRow("", self.export)
        form.addRow("PDF folder", export_row)

        self.status = QLabel()
        self.status.setWordWrap(True)
        form.addRow("", self.status)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText("Create figures")
        buttons.accepted.connect(self.create_figures)
        buttons.rejected.connect(self.reject)

        root = QVBoxLayout(self)
        root.addLayout(form)
        root.addWidget(buttons)

        self.trench_combo.layerChanged.connect(self._trench_layer_changed)
        self._trench_layer_changed(self.trench_combo.currentLayer())
        self._update_page_controls()

    # ---- helpers

    def _basemap_combo(self, current):
        combo = QComboBox()
        for key, spec in basemaps.BASEMAPS.items():
            combo.addItem(spec[0], key)
        idx = combo.findData(current)
        combo.setCurrentIndex(idx if idx >= 0 else 0)
        return combo

    def _select_template(self, path):
        idx = self.template.findData(path)
        if idx < 0:
            idx = self.template.count() - 1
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
        use_page = not self.template.currentData()
        self.page_size.setEnabled(use_page)
        self.orientation.setEnabled(use_page)

    def _choose_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "Folder for the PDFs", self.export_folder.text())
        if folder:
            self.export_folder.setText(folder)

    def _trench_layer_changed(self, layer):
        self.id_field.setLayer(layer)
        if layer is None:
            return
        self.selected_only.setChecked(layer.selectedFeatureCount() > 0)
        # guess the id field: first field whose name mentions trench / id / name / no
        for hint in ("trench", "tr_", "id", "name", "no"):
            for f in layer.fields():
                if hint in f.name().lower() and f.name().lower() != "fid":
                    self.id_field.setField(f.name())
                    return

    def _progress(self, done, total, text):
        self.status.setText(f"Building {done + 1 if done < total else total} of {total}: {text}")
        QApplication.processEvents()

    # ---- run

    def create_figures(self):
        layer = self.trench_combo.currentLayer()
        if layer is None:
            QMessageBox.warning(self, TITLE, "Choose a trench polygon layer first.")
            return
        export_folder = self.export_folder.text().strip() if self.export.isChecked() else ""
        if self.export.isChecked() and not export_folder:
            QMessageBox.warning(self, TITLE, "Choose a folder for the PDFs, or untick the export option.")
            return

        site = self.site_combo.currentLayer()
        settings = TrenchSettings(
            trench_layer=layer,
            id_field=self.id_field.currentField(),
            selected_only=self.selected_only.isChecked(),
            site_layer=site,
            site_selected_only=bool(site and site.selectedFeatureCount()),
            site_name=self.site_name.text().strip(),
            start_number=self.start_number.value(),
            title_pattern=self.title_pattern.text().strip() or "Figure {n}: Trench {trench}",
            page_size=self.page_size.currentText(),
            landscape=self.orientation.currentText() == "Landscape",
            margin_pct=self.margin.value(),
            scale=self.scale.currentData(),
            main_basemap=self.main_basemap.currentData(),
            mini_basemap=self.mini_basemap.currentData(),
            include_visible_layers=self.visible_layers.isChecked(),
            template_path=self.template.currentData() or "",
            export_folder=export_folder,
        )
        QgsSettings().setValue(LAST_TEMPLATE_KEY, settings.template_path)
        QgsSettings().setValue(MAIN_BASEMAP_KEY, settings.main_basemap)
        QgsSettings().setValue(MINI_BASEMAP_KEY, settings.mini_basemap)
        if export_folder:
            QgsSettings().setValue(LAST_EXPORT_KEY, export_folder)

        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            layouts, pdfs, warnings = build_trench_figures(settings, self._progress)
        except Exception as e:
            QApplication.restoreOverrideCursor()
            QMessageBox.critical(self, TITLE, f"Could not build the trench figures:\n{e}")
            self.status.setText("")
            return
        QApplication.restoreOverrideCursor()

        for w in warnings:
            self.iface.messageBar().pushMessage(TITLE, w, Qgis.MessageLevel.Warning, 10)
        first, last = settings.start_number, settings.start_number + len(layouts) - 1
        msg = f"Created {len(layouts)} trench figure layouts (Figure {first}–{last})."
        if pdfs:
            msg += f" Exported {len(pdfs)} PDFs to {export_folder}."
        self.iface.messageBar().pushMessage(TITLE, msg, Qgis.MessageLevel.Success, 10)
        if layouts:
            self.iface.openLayoutDesigner(layouts[0])
        self.accept()
