"""Regenerate the trench figure template(s) in figure1_composer/templates/trench/.

Run with QGIS's Python, e.g. from the repo root:
    QT_QPA_PLATFORM=offscreen python3 tools/make_trench_templates.py
or paste into the QGIS Python console (set REPO first).

Each template follows the trench figure conventions: map items 'Main map' and
'Minimap', labels 'Title' and 'Credits', and one legend. The plugin adds the
scale bar, scale text and north arrow to the main map itself.
"""

import os
import sys

from qgis.PyQt.QtCore import QRectF, Qt
from qgis.PyQt.QtGui import QColor, QFont
from qgis.core import (
    Qgis, QgsApplication, QgsLegendStyle, QgsFillSymbol, QgsLayoutItemLabel, QgsLayoutItemLegend, QgsLayoutItemMap,
    QgsLayoutItemPage, QgsLayoutItemShape, QgsLayoutMeasurement, QgsPrintLayout, QgsProject,
    QgsCoordinateReferenceSystem, QgsReadWriteContext, QgsRectangle, QgsTextFormat,
)

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(REPO, "figure1_composer", "templates", "trench")


def _fmt(size, bold=False, color=QColor(0, 0, 0)):
    font = QFont("Arial")
    font.setBold(bold)
    fmt = QgsTextFormat()
    fmt.setFont(font)
    fmt.setSize(size)
    fmt.setColor(color)
    return fmt


def page(layout, size, landscape):
    layout.initializeDefaults()
    o = QgsLayoutItemPage.Orientation.Landscape if landscape else QgsLayoutItemPage.Orientation.Portrait
    layout.pageCollection().page(0).setPageSize(size, o)


def box(layout, x, y, w, h, fill="255,255,255,0", stroke="0,0,0,255", width="0.35", item_id=""):
    shape = QgsLayoutItemShape(layout)
    shape.setShapeType(QgsLayoutItemShape.Shape.Rectangle)
    shape.setSymbol(QgsFillSymbol.createSimple({"color": fill, "outline_color": stroke, "outline_width": width}))
    layout.addLayoutItem(shape)
    shape.attemptSetSceneRect(QRectF(x, y, w, h))
    if item_id:
        shape.setId(item_id)
    return shape


def label(layout, text, x, y, w, h, size=8, bold=False, item_id="", halign=Qt.AlignmentFlag.AlignLeft,
          valign=Qt.AlignmentFlag.AlignVCenter, color=QColor(0, 0, 0)):
    item = QgsLayoutItemLabel(layout)
    item.setText(text)
    item.setTextFormat(_fmt(size, bold, color))
    item.setHAlign(halign)
    item.setVAlign(valign)
    item.setMarginX(1.5)
    layout.addLayoutItem(item)
    item.attemptSetSceneRect(QRectF(x, y, w, h))
    if item_id:
        item.setId(item_id)
    return item


def map_item(layout, x, y, w, h, item_id):
    m = QgsLayoutItemMap(layout)
    layout.addLayoutItem(m)
    m.attemptSetSceneRect(QRectF(x, y, w, h))
    m.setFrameEnabled(True)
    m.setFrameStrokeWidth(QgsLayoutMeasurement(0.35, Qgis.LayoutUnit.Millimeters))
    m.setId(item_id)
    # a real extent (any will do, the plugin replaces it): an empty one gives the map a NaN size
    m.setCrs(QgsCoordinateReferenceSystem("EPSG:27700"))
    m.setExtent(QgsRectangle(400000, 300000, 400000 + w * 10, 300000 + h * 10))
    return m


DATE = "Date: [% format_date(now(), 'dd/MM/yyyy') %]"


def legend(layout, x, y, columns=1):
    lg = QgsLayoutItemLegend(layout)
    lg.setTitle("Key")
    for style, size, bold in [(QgsLegendStyle.Style.Title, 8, True), (QgsLegendStyle.Style.Group, 7, True),
                              (QgsLegendStyle.Style.Subgroup, 7, True), (QgsLegendStyle.Style.SymbolLabel, 7, False)]:
        lg.rstyle(style).setTextFormat(_fmt(size, bold))
    lg.setColumnCount(columns)
    lg.setSplitLayer(False)
    lg.setBackgroundEnabled(False)
    layout.addLayoutItem(lg)
    lg.attemptSetSceneRect(QRectF(x, y, 40, 20))
    return lg


def title_block(layout, x, y, w, h):
    """Site and date / figure title."""
    box(layout, x, y, w, h)
    row = h / 3
    label(layout, "Site: [% @fig_site_name %]", x, y, w * 0.65, row, size=7)
    label(layout, DATE, x + w * 0.65, y, w * 0.35, row, size=7, halign=Qt.AlignmentFlag.AlignRight)
    label(layout, "Figure title", x, y + row, w, row * 2, size=10, bold=True, item_id="Title")
    box(layout, x, y + row, w, 0.01, width="0.2")


def inset_minimap():
    """A4 landscape: full-width main map with an inset minimap, title strip along the bottom."""
    layout = QgsPrintLayout(QgsProject.instance())
    page(layout, "A4", True)
    box(layout, 5, 5, 287, 200, width="0.5")
    map_item(layout, 5, 5, 287, 165, "Main map")
    mini = map_item(layout, 222, 117, 66, 49, "Minimap")
    mini.setFrameStrokeWidth(QgsLayoutMeasurement(0.5, Qgis.LayoutUnit.Millimeters))
    legend(layout, 8, 172, columns=3)
    label(layout, "Credits", 140, 172, 60, 31, size=5, item_id="Credits", valign=Qt.AlignmentFlag.AlignBottom)
    title_block(layout, 202, 170, 90, 35)
    return layout


TEMPLATES = {
    "Trench - A4 landscape": inset_minimap,
}


def main():
    os.makedirs(OUT, exist_ok=True)
    for name, fn in TEMPLATES.items():
        layout = fn()
        path = os.path.join(OUT, f"{name}.qpt")
        if not layout.saveAsTemplate(path, QgsReadWriteContext()):
            raise RuntimeError(f"Could not write {path}")
        print("wrote", path)


if __name__ == "__main__":
    app = QgsApplication([], False) if not QgsApplication.instance() else None
    if app:
        app.initQgis()
    main()
    if app:
        app.exitQgis()
    sys.exit(0)
