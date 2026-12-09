"""Build one numbered trench figure per trench: a main map and a minimap.

Each figure is its own print layout:
  * the main map is centred on the trench (background mapping optional), at a
    standard scale (1:100, 1:200 ...) or fitted exactly to the trench;
  * the minimap shows the site boundary and all trenches over OpenStreetMap,
    with a box marking the area the main map shows.

Template conventions (all optional), as for Figure 1:
  * map items with ids 'Main map' and 'Minimap' (or just the two largest maps,
    the largest being the main map);
  * otherwise an item with id 'Figure area' marks where the two maps go;
  * labels with ids 'Title' and 'Credits'; the first legend item is filled;
  * any label can use [% @fig_title %], [% @fig_number %], [% @fig_trench %], [% @fig_site_name %].
"""

import os
import re
from dataclasses import dataclass, field

from qgis.PyQt.QtCore import QRectF
from qgis.PyQt.QtGui import QColor
from qgis.core import (
    Qgis, QgsCoordinateTransform, QgsExpressionContextUtils, QgsFeature, QgsFeatureRequest, QgsField,
    QgsFillSymbol, QgsGeometry, QgsLayoutExporter, QgsLayoutItemLabel, QgsLayoutItemLegend,
    QgsLayoutItemMap, QgsLayoutItemPage, QgsLayoutItemPicture, QgsLayoutPoint, QgsMapLayerLegendUtils,
    QgsPalLayerSettings,
    QgsPrintLayout, QgsProject, QgsProperty, QgsRectangle, QgsRuleBasedRenderer,
    QgsSingleSymbolRenderer, QgsTextBufferSettings, QgsVectorLayer, QgsVectorLayerSimpleLabeling,
)

if Qgis.versionInt() >= 33800:  # QgsField takes QMetaType from QGIS 3.38 (required on Qt6)
    from qgis.PyQt.QtCore import QMetaType
    STRING_TYPE, INT_TYPE = QMetaType.Type.QString, QMetaType.Type.Int
else:
    from qgis.PyQt.QtCore import QVariant
    STRING_TYPE, INT_TYPE = QVariant.String, QVariant.Int

from . import storage
from .layout_builder import (
    BNG, NORTH_ARROW, _add_label, _add_scalebar, _buffered, _configure_legend, _item_by_id,
    _items_of, _load_template, _mm, _new_map, _scene_rect, _setup_map, _text_format,
    _unique_layout_name,
)

MAIN_MAP_ID = "Main map"
MINIMAP_ID = "Minimap"

# Scales the main map rounds up to when "standard scale" is chosen.
NICE_SCALES = [20, 50, 100, 200, 250, 500, 1000, 1250, 2000, 2500, 5000, 10000, 25000, 50000]

TRENCH_STYLE = {"color": "0,112,192,90", "outline_color": "0,70,140,255", "outline_width": "0.5"}
OTHER_TRENCH_STYLE = {"style": "no", "outline_color": "0,70,140,255", "outline_width": "0.25"}
SITE_STYLE = {"style": "no", "outline_color": "230,0,0,255", "outline_width": "0.6",
              "outline_style": "dash"}
OVERVIEW_STYLE = {"color": "255,0,0,40", "outline_color": "230,0,0,255", "outline_width": "0.6"}


@dataclass
class TrenchSettings:
    trench_layer: QgsVectorLayer
    id_field: str
    selected_only: bool = False
    site_layer: QgsVectorLayer = None  # optional; drawn on both maps
    site_selected_only: bool = False
    site_name: str = ""
    start_number: int = 2
    title_pattern: str = "Figure {n}: Trench {trench}"
    page_size: str = "A4"
    landscape: bool = True
    margin_pct: int = 30
    scale: int = -1  # -1 = round up to a standard scale, 0 = fit exactly, >0 = this fixed scale
    background_on_main: bool = True
    template_path: str = ""
    export_folder: str = ""  # export each figure as a PDF here when set
    warnings: list = field(default_factory=list)


# --------------------------------------------------------------------------- data

def _natural_key(value):
    """Sort 'Tr 2' before 'Tr 10'."""
    text = "" if value is None else str(value)
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", text)]


def _to_bng(layer, geom):
    g = QgsGeometry(geom)
    g.transform(QgsCoordinateTransform(layer.crs(), BNG, QgsProject.instance()))
    return g


def _trenches(s):
    """[(trench id text, BNG geometry)] in natural order of the id field."""
    layer = s.trench_layer
    use_sel = s.selected_only and layer.selectedFeatureCount()
    feats = layer.selectedFeatures() if use_sel else layer.getFeatures(QgsFeatureRequest())
    out = []
    for f in feats:
        if not f.hasGeometry() or f.geometry().isEmpty():
            continue
        value = f[s.id_field] if s.id_field else f.id()
        text = "" if value is None or str(value) == "NULL" else str(value).strip()
        out.append((text or str(f.id()), _to_bng(layer, f.geometry())))
    if not out:
        raise RuntimeError(f"“{layer.name()}” has no trenches with geometry.")
    out.sort(key=lambda t: _natural_key(t[0]))
    return out


def _site_geometries(s):
    layer = s.site_layer
    if layer is None:
        return []
    use_sel = s.site_selected_only and layer.selectedFeatureCount()
    feats = layer.selectedFeatures() if use_sel else layer.getFeatures()
    return [_to_bng(layer, f.geometry()) for f in feats if f.hasGeometry()]


def _trench_layer(trenches, start):
    """Memory layer of all trenches with their id and figure number."""
    layer = QgsVectorLayer("MultiPolygon?crs=EPSG:27700", "Trenches", "memory")
    dp = layer.dataProvider()
    dp.addAttributes([QgsField("trench", STRING_TYPE), QgsField("fig_no", INT_TYPE)])
    layer.updateFields()
    feats = []
    for i, (tid, g) in enumerate(trenches):
        f = QgsFeature(layer.fields())
        g = QgsGeometry(g)
        g.convertToMultiType()
        f.setGeometry(g)
        f.setAttributes([tid, start + i])
        feats.append(f)
    dp.addFeatures(feats)
    layer.updateExtents()
    layer.setRenderer(_trench_renderer())
    return layer


def _trench_renderer():
    """This figure's trench filled, the others outlined. Each layout sets @fig_number."""
    root = QgsRuleBasedRenderer.Rule(None)
    current = QgsRuleBasedRenderer.Rule(QgsFillSymbol.createSimple(TRENCH_STYLE),
                                        filterExp='"fig_no" = @fig_number', label="This trench")
    others = QgsRuleBasedRenderer.Rule(QgsFillSymbol.createSimple(OTHER_TRENCH_STYLE),
                                       filterExp="ELSE", label="Other trenches", elseRule=True)
    root.appendChild(current)
    root.appendChild(others)
    return QgsRuleBasedRenderer(root)


def _site_layer(geoms, name):
    layer = QgsVectorLayer("MultiPolygon?crs=EPSG:27700", f"Site boundary – {name}", "memory")
    feats = []
    for g in geoms:
        g = QgsGeometry(g)
        g.convertToMultiType()
        f = QgsFeature()
        f.setGeometry(g)
        feats.append(f)
    layer.dataProvider().addFeatures(feats)
    layer.updateExtents()
    layer.setRenderer(QgsSingleSymbolRenderer(QgsFillSymbol.createSimple(SITE_STYLE)))
    return layer


def _label_trenches(layer):
    """Trench ids, on the main map only."""
    pal = QgsPalLayerSettings()
    pal.fieldName = "trench"
    fmt = _text_format(8, bold=True)
    fmt.setColor(QColor(0, 50, 110))
    buf = QgsTextBufferSettings()
    buf.setEnabled(True)
    buf.setSize(0.8)
    buf.setColor(QColor(255, 255, 255))
    fmt.setBuffer(buf)
    pal.setFormat(fmt)
    try:
        show = QgsPalLayerSettings.Property.Show
    except AttributeError:
        show = QgsPalLayerSettings.Show
    pal.dataDefinedProperties().setProperty(show, QgsProperty.fromExpression(f"@map_id = '{MAIN_MAP_ID}'"))
    layer.setLabeling(QgsVectorLayerSimpleLabeling(pal))
    layer.setLabelsEnabled(True)


# --------------------------------------------------------------------------- layout helpers

def _panel_rects(area, landscape):
    """Main map and minimap rects inside `area`, plus the rect left over for legend/credits."""
    x, y, w, h = area.x(), area.y(), area.width(), area.height()
    if landscape:
        main = QRectF(x, y, w * 0.7, h)
        side_w = w - main.width()
        mini = QRectF(main.right(), y, side_w, min(side_w, h * 0.55))
        rest = QRectF(main.right(), mini.bottom(), side_w, h - mini.height())
    else:
        main = QRectF(x, y, w, h * 0.68)
        mini = QRectF(x, main.bottom(), w * 0.5, h - main.height())
        rest = QRectF(mini.right(), mini.top(), w - mini.width(), mini.height())
    return main, mini, rest


def _template_maps(layout):
    maps = _items_of(layout, QgsLayoutItemMap)
    main = mini = None
    for m in maps:
        key = m.id().strip().lower()
        if key.startswith("main"):
            main = m
        elif key.startswith(("mini", "overview", "key", "inset")):
            mini = m
    if main and mini:
        return main, mini
    if len(maps) >= 2:
        maps.sort(key=lambda m: m.rect().width() * m.rect().height(), reverse=True)
        return maps[0], maps[1]
    return None


def _nice_scale(scale):
    for s in NICE_SCALES:
        if scale <= s:
            return s
    step = 10 ** (len(str(int(scale))) - 1)
    return int(-(-scale // step) * step)


def _set_main_scale(map_item, extent, mode):
    """Centre on `extent`, then apply the scale mode."""
    map_item.zoomToExtent(extent)
    if mode == -1:
        map_item.setScale(_nice_scale(map_item.scale()))
    elif mode > 0:
        map_item.setScale(mode)


def _add_overview(minimap, main_map):
    overview = minimap.overview()
    overview.setLinkedMap(main_map)
    overview.setFrameSymbol(QgsFillSymbol.createSimple(OVERVIEW_STYLE))
    overview.setEnabled(True)
    return overview


def _name_trench_legend(layout, trenches):
    """Head the trench entry 'Trenches', with 'This trench' / 'Other trenches' below it."""
    for legend in _items_of(layout, QgsLayoutItemLegend):
        node = legend.model().rootGroup().findLayer(trenches)
        if node is None:
            continue
        node.setName("Trenches")
        QgsMapLayerLegendUtils.setLegendNodeUserLabel(node, 0, "This trench")
        QgsMapLayerLegendUtils.setLegendNodeUserLabel(node, 1, "Other trenches")
        legend.model().refreshLayerLegend(node)
        legend.adjustBoxSize()
        legend.refresh()


def _title(pattern, n, trench, site):
    return (pattern.replace("{n}", str(n)).replace("{trench}", trench).replace("{site}", site))


def _safe_filename(text):
    return re.sub(r'[\\/:*?"<>|]+', "_", text).strip() or "figure"


def export_pdf(layout, folder):
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, _safe_filename(layout.name()) + ".pdf")
    result = QgsLayoutExporter(layout).exportToPdf(path, QgsLayoutExporter.PdfExportSettings())
    if result != QgsLayoutExporter.ExportResult.Success:
        raise RuntimeError(f"Could not export {path}")
    return path


# --------------------------------------------------------------------------- one figure

def _build_one(s, number, trench_id, trench_geom, trenches, site, osm, site_bbox):
    project = QgsProject.instance()
    title = _title(s.title_pattern, number, trench_id, s.site_name)

    layout = QgsPrintLayout(project)
    if s.template_path:
        _load_template(layout, s.template_path)
    else:
        layout.initializeDefaults()
        orientation = (QgsLayoutItemPage.Orientation.Landscape if s.landscape
                       else QgsLayoutItemPage.Orientation.Portrait)
        layout.pageCollection().page(0).setPageSize(s.page_size, orientation)
    layout.setName(_unique_layout_name(f"Figure {number} – Trench {trench_id}"))
    page = layout.pageCollection().page(0).pageSize()
    page_w, page_h = page.width(), page.height()

    for k, v in [("fig_title", title), ("fig_number", number), ("fig_trench", trench_id),
                 ("fig_site_name", s.site_name)]:
        QgsExpressionContextUtils.setLayoutVariable(layout, k, v)

    # ---- where the maps go
    template_maps = _template_maps(layout) if s.template_path else None
    rest = None
    if template_maps:
        main_map, minimap = template_maps
        rect_main, rect_mini = _scene_rect(main_map), _scene_rect(minimap)
    else:
        placeholder = _item_by_id(layout, "figure area") if s.template_path else None
        if placeholder is not None:
            area = _scene_rect(placeholder)
            layout.removeLayoutItem(placeholder)
        else:
            m, title_h = 10, 12
            area = QRectF(m, m + title_h, page_w - 2 * m, page_h - 2 * m - title_h)
            if s.template_path:
                s.warnings.append("The template has no 'Figure area' item or two map items, "
                                  "so the maps were placed using the built-in arrangement.")
        rect_main, rect_mini, rest = _panel_rects(area, area.width() >= area.height())
        main_map, minimap = _new_map(layout, rect_main), _new_map(layout, rect_mini)

    # ---- maps
    main_layers = [trenches] + ([site] if site else []) + ([osm] if s.background_on_main else [])
    extent_main = _buffered(trench_geom.boundingBox(), s.margin_pct / 100.0, min_size=10)
    _setup_map(main_map, main_layers, extent_main, MAIN_MAP_ID)
    _set_main_scale(main_map, extent_main, s.scale)

    mini_layers = [trenches] + ([site] if site else []) + [osm]
    _setup_map(minimap, mini_layers, _buffered(site_bbox, 0.15, min_size=100), MINIMAP_ID)
    _add_overview(minimap, main_map)

    # ---- title
    title_item = _item_by_id(layout, "title") if s.template_path else None
    if isinstance(title_item, QgsLayoutItemLabel):
        title_item.setText(title)
    elif not s.template_path:
        _add_label(layout, title, 10, 9, size=14, bold=True, w=page_w - 20, h=9)

    # ---- scale bar, scale text, north arrow
    _add_scalebar(layout, main_map, rect_main.left() + 3, rect_main.bottom() - 3)
    paper = s.page_size if not s.template_path else ""
    scale_text = (f"Scale 1:[% format_number(item_variables('{MAIN_MAP_ID}')['map_scale'], 0) %]"
                  + (f" at {paper}" if paper else ""))
    _add_label(layout, scale_text, rect_main.left() + 2, rect_main.top() + 2, size=8, bold=True, background=True)

    arrow = QgsLayoutItemPicture(layout)
    arrow.setPicturePath(NORTH_ARROW)
    layout.addLayoutItem(arrow)
    arrow.attemptSetSceneRect(QRectF(rect_main.right() - 14, rect_main.top() + 3, 10, 14))
    arrow.setLinkedMap(main_map)
    arrow.setBackgroundEnabled(True)
    arrow.setBackgroundColor(QColor(255, 255, 255, 200))

    # ---- legend
    entries = [(trenches, "This trench")] + ([(site, "Site boundary")] if site else [])
    template_legends = _items_of(layout, QgsLayoutItemLegend) if s.template_path else []
    if template_legends:
        _configure_legend(template_legends[0], main_map, entries, template_legends[0].columnCount())
    else:
        legend = QgsLayoutItemLegend(layout)
        layout.addLayoutItem(legend)
        _configure_legend(legend, main_map, entries, 1)
        legend.setBackgroundEnabled(True)
        legend.setBackgroundColor(QColor(255, 255, 255, 230))
        legend.adjustBoxSize()
        if rest is not None:
            legend.attemptMove(QgsLayoutPoint(rest.left() + 3, rest.top() + 3))
        else:
            legend.setFrameEnabled(True)
            legend.setFrameStrokeWidth(_mm(0.2))
            legend.attemptMove(QgsLayoutPoint(rect_main.right() - legend.rect().width() - 3,
                                              rect_main.bottom() - legend.rect().height() - 3))

    _name_trench_legend(layout, trenches)

    # ---- credits
    credits = "Basemap © OpenStreetMap contributors."
    credits_item = _item_by_id(layout, "credits") if s.template_path else None
    if isinstance(credits_item, QgsLayoutItemLabel):
        credits_item.setText(credits)
    elif rest is not None:
        _add_label(layout, credits, rest.left() + 3, rest.bottom() - 8, size=6, w=rest.width() - 6, h=6)
    else:
        label = _add_label(layout, credits, rect_mini.left() + 1, rect_mini.bottom() - 5, size=5,
                           w=rect_mini.width() - 2, h=4)
        label.setBackgroundEnabled(True)
        label.setBackgroundColor(QColor(255, 255, 255, 200))

    project.layoutManager().addLayout(layout)
    return layout


# --------------------------------------------------------------------------- all figures

def build_trench_figures(s: TrenchSettings, progress=None):
    """Build one layout per trench. Returns (layouts, exported pdf paths, warnings).

    `progress(done, total, text)` is called before each figure, if given."""
    s.warnings = []
    trench_list = _trenches(s)
    site_geoms = _site_geometries(s)
    if s.site_layer is not None and not site_geoms:
        s.warnings.append(f"“{s.site_layer.name()}” has no features, so no site boundary is shown.")

    gpkg, tag = storage.gpkg_path(), storage.new_tag()
    name = s.site_name or s.trench_layer.name()
    trenches = storage.persist(_trench_layer(trench_list, s.start_number), f"trenches_{tag}",
                               f"Trench figures – trenches – {name}", gpkg)
    _label_trenches(trenches)
    site = None
    if site_geoms:
        site = storage.persist(_site_layer(site_geoms, name), f"trench_site_{tag}",
                               f"Trench figures – site boundary – {name}", gpkg)
    osm = storage.figure_osm()

    site_bbox = QgsRectangle(site.extent()) if site else QgsRectangle(trenches.extent())
    if site:
        site_bbox.combineExtentWith(trenches.extent())

    layouts, pdfs = [], []
    total = len(trench_list)
    for i, (tid, geom) in enumerate(trench_list):
        number = s.start_number + i
        if progress:
            progress(i, total, f"Figure {number} – Trench {tid}")
        layout = _build_one(s, number, tid, geom, trenches, site, osm, site_bbox)
        layouts.append(layout)
        if s.export_folder:
            try:
                pdfs.append(export_pdf(layout, s.export_folder))
            except RuntimeError as e:
                s.warnings.append(str(e))
    if progress:
        progress(total, total, "Done")
    return layouts, pdfs, s.warnings
