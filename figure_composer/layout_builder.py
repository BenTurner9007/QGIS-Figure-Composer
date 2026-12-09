"""Build the three-panel 'Figure 1: Site location' print layout."""

from dataclasses import dataclass

from qgis.PyQt.QtCore import QRectF
from qgis.PyQt.QtGui import QColor, QFont
from qgis.PyQt.QtXml import QDomDocument
from qgis.core import (
    Qgis,
    QgsCoordinateReferenceSystem, QgsCoordinateTransform, QgsExpressionContextUtils, QgsFeature,
    QgsFeatureRequest, QgsReadWriteContext,
    QgsFillSymbol, QgsGeometry, QgsLayoutItemLabel, QgsLayoutItemLegend, QgsLayoutItemMap,
    QgsLayoutItemPage, QgsLayoutItemPicture, QgsLayoutMeasurement, QgsLayoutItemScaleBar, QgsLayoutPoint,
    QgsLayoutSize, QgsMapLayerLegendUtils, QgsMarkerSymbol, QgsPalLayerSettings, QgsPrintLayout, QgsProject,
    QgsProperty, QgsRasterLayer, QgsRectangle, QgsSingleSymbolRenderer, QgsTextBufferSettings,
    QgsTextFormat, QgsVectorLayer, QgsVectorLayerSimpleLabeling,
)

from . import basemaps, counties, storage

BNG = QgsCoordinateReferenceSystem("EPSG:27700")
COUNTY_MAP_ID = "Map B - County"
NORTH_ARROW = ":/images/north_arrows/layout_default_north_arrow.svg"


@dataclass
class FigureSettings:
    site_layer: QgsVectorLayer
    selected_only: bool
    site_name: str
    title: str
    page_size: str = "A4"
    landscape: bool = True
    margin_pct: int = 60
    osm_on_county_map: bool = False  # draw the background mapping behind map B too
    basemap: str = "osm"  # key of basemaps.BASEMAPS, used for map A (and B if osm_on_county_map)
    resolution: str = "BGC"
    template_path: str = ""  # optional .qpt layout template


# --------------------------------------------------------------------------- helpers

def os_grid_ref(e, n):
    """Ordnance Survey (GB) 10-figure grid reference, e.g. 'SU 12345 67890'."""
    e100k, n100k = int(e // 100000), int(n // 100000)
    if not (0 <= e100k < 7 and 0 <= n100k < 13):
        return None
    l1 = (19 - n100k) - (19 - n100k) % 5 + (e100k + 10) // 5
    l2 = ((19 - n100k) * 5) % 25 + e100k % 5
    l1 += l1 > 7  # the grid alphabet skips 'I'
    l2 += l2 > 7
    return f"{chr(65 + l1)}{chr(65 + l2)} {int(e % 100000):05d} {int(n % 100000):05d}"


def _mm(v):
    return QgsLayoutMeasurement(v, Qgis.LayoutUnit.Millimeters)


def _text_format(size, bold=False):
    font = QFont("Arial")
    font.setBold(bold)
    fmt = QgsTextFormat()
    fmt.setFont(font)
    fmt.setSize(size)
    return fmt


def _add_label(layout, text, x, y, size=9, bold=False, w=None, h=None, background=False):
    label = QgsLayoutItemLabel(layout)
    label.setText(text)
    if hasattr(label, "setTextFormat"):
        label.setTextFormat(_text_format(size, bold))
    else:  # QGIS < 3.24
        font = QFont("Arial", size)
        font.setBold(bold)
        label.setFont(font)
    layout.addLayoutItem(label)
    if w and h:
        label.attemptSetSceneRect(QRectF(x, y, w, h))
    else:
        label.adjustSizeToText()
        label.attemptMove(QgsLayoutPoint(x, y))
    if background:
        label.setBackgroundEnabled(True)
        label.setBackgroundColor(QColor(255, 255, 255, 230))
        label.setFrameEnabled(True)
        label.setFrameStrokeWidth(_mm(0.2))
        label.setMarginX(1.2)
        label.setMarginY(0.8)
        label.adjustSizeToText()
    if not (w and h):
        # adjustSizeToText can measure short (seen in QGIS 4), which wraps the end of the
        # text out of sight. Never go narrower than a rough estimate from the character count
        # (about 0.58 em per character, 1 pt = 0.3528 mm).
        r = label.rect()
        longest = max((len(line) for line in text.splitlines()), default=0)
        estimate = longest * size * 0.3528 * 0.58 + 2.5
        label.attemptResize(QgsLayoutSize(max(r.width() + 1.5, estimate), r.height(), Qgis.LayoutUnit.Millimeters))
    return label


def _add_scalebar(layout, map_item, x, y):
    sb = QgsLayoutItemScaleBar(layout)
    sb.setStyle("Single Box")
    sb.setLinkedMap(map_item)
    sb.applyDefaultSize(sb.guessUnits())
    sb.setNumberOfSegmentsLeft(0)
    sb.setNumberOfSegments(2)
    sb.setBackgroundEnabled(False)
    fmt = _text_format(7)
    buf = QgsTextBufferSettings()
    buf.setEnabled(True)
    buf.setSize(1.0)
    buf.setColor(QColor(255, 255, 255))
    fmt.setBuffer(buf)
    sb.setTextFormat(fmt)
    layout.addLayoutItem(sb)
    sb.update()
    sb.attemptMove(QgsLayoutPoint(x, y - sb.rect().height()))
    return sb


def _buffered(rect, frac, min_size=0):
    w = max(rect.width(), min_size)
    h = max(rect.height(), min_size)
    c = rect.center()
    pad = max(w, h) * frac
    return QgsRectangle(c.x() - w / 2 - pad, c.y() - h / 2 - pad, c.x() + w / 2 + pad, c.y() + h / 2 + pad)


# --------------------------------------------------------------------------- figure layers

def _site_geometry(settings):
    layer = settings.site_layer
    feats = layer.selectedFeatures() if settings.selected_only and layer.selectedFeatureCount() else list(layer.getFeatures())
    geoms = [f.geometry() for f in feats if f.hasGeometry()]
    if not geoms:
        raise RuntimeError(f"“{layer.name()}” has no features with geometry.")
    xform = QgsCoordinateTransform(layer.crs(), BNG, QgsProject.instance())
    out = []
    for g in geoms:
        g = QgsGeometry(g)
        g.transform(xform)
        out.append(g)
    return out


def _site_boundary_layer(geoms, name):
    layer = QgsVectorLayer("MultiPolygon?crs=EPSG:27700", f"Site boundary – {name}", "memory")
    feats = []
    for g in geoms:
        f = QgsFeature()
        g.convertToMultiType()
        f.setGeometry(g)
        feats.append(f)
    layer.dataProvider().addFeatures(feats)
    layer.updateExtents()
    layer.setRenderer(QgsSingleSymbolRenderer(QgsFillSymbol.createSimple({
        "style": "no", "outline_color": "230,0,0,255", "outline_width": "0.7",
    })))
    return layer


def _site_point_layer(centroid, name):
    layer = QgsVectorLayer("Point?crs=EPSG:27700", f"Site location – {name}", "memory")
    f = QgsFeature()
    f.setGeometry(centroid)
    layer.dataProvider().addFeatures([f])
    layer.updateExtents()
    layer.setRenderer(QgsSingleSymbolRenderer(QgsMarkerSymbol.createSimple({
        "name": "circle", "color": "230,0,0,255", "outline_color": "255,255,255,255",
        "outline_width": "0.4", "size": "3",
    })))
    return layer


def _find_site_county(counties_layer, site_geom):
    """County with the largest overlap with the site (or nearest, for offshore sites)."""
    xform = QgsCoordinateTransform(BNG, counties_layer.crs(), QgsProject.instance())
    g = QgsGeometry(site_geom)
    g.transform(xform)

    best, best_area = None, -1.0
    for f in counties_layer.getFeatures(QgsFeatureRequest().setFilterRect(g.boundingBox())):
        if f.geometry().intersects(g):
            area = f.geometry().intersection(g).area()
            if area > best_area:
                best, best_area = f, area
    if best is None:
        best = min(counties_layer.getFeatures(), key=lambda f: f.geometry().distance(g))
    return best


def _site_county_layer(counties_layer, county_feat, county_name):
    layer = QgsVectorLayer(f"MultiPolygon?crs={counties_layer.crs().authid()}", f"Site county – {county_name}", "memory")
    dp = layer.dataProvider()
    dp.addAttributes(counties_layer.fields().toList())
    layer.updateFields()
    f = QgsFeature(layer.fields())
    f.setGeometry(county_feat.geometry())
    f.setAttributes(county_feat.attributes())
    dp.addFeatures([f])
    layer.updateExtents()
    layer.setRenderer(QgsSingleSymbolRenderer(QgsFillSymbol.createSimple({
        "color": "240,140,80,110", "outline_color": "190,70,20,255", "outline_width": "0.5",
    })))
    return layer


def _label_in_county_map(layer, field, color, bold=False, is_expression=False):
    """Label a layer, but only inside map B (labels would clutter the UK map).

    Labelling the site point also makes it a label obstacle, so the county
    name never sits on top of the site marker."""
    pal = QgsPalLayerSettings()
    pal.fieldName = field
    pal.isExpression = is_expression
    fmt = _text_format(7, bold)
    fmt.setColor(color)
    buf = QgsTextBufferSettings()
    buf.setEnabled(True)
    buf.setSize(0.7)
    buf.setColor(QColor(255, 255, 255))
    fmt.setBuffer(buf)
    pal.setFormat(fmt)
    try:
        show = QgsPalLayerSettings.Property.Show
    except AttributeError:
        show = QgsPalLayerSettings.Show
    pal.dataDefinedProperties().setProperty(show, QgsProperty.fromExpression(f"@map_id = '{COUNTY_MAP_ID}'"))
    layer.setLabeling(QgsVectorLayerSimpleLabeling(pal))
    layer.setLabelsEnabled(True)
    layer.triggerRepaint()


# --------------------------------------------------------------------------- layout

def _unique_layout_name(base):
    manager = QgsProject.instance().layoutManager()
    name, i = base, 2
    while manager.layoutByName(name):
        name, i = f"{base} ({i})", i + 1
    return name


def _panel_rects(area, landscape):
    """Split `area` into touching rects for maps A, B and C (no gaps between frames)."""
    x, y, w, h = area.x(), area.y(), area.width(), area.height()
    if landscape:
        a = QRectF(x, y, w * 0.62, h)
        b = QRectF(a.right(), y, w - a.width(), h * 0.45)
        c = QRectF(a.right(), b.bottom(), b.width(), h - b.height())
    else:
        a = QRectF(x, y, w, h * 0.55)
        b = QRectF(x, a.bottom(), w / 2, h - a.height())
        c = QRectF(b.right(), b.top(), w - b.width(), b.height())
    return a, b, c


def _scene_rect(item):
    return item.mapRectToScene(item.rect())


def _items_of(layout, cls):
    return [i for i in layout.items() if isinstance(i, cls)]


def _item_by_id(layout, item_id):
    for i in layout.items():
        if hasattr(i, "id") and i.id().strip().lower() == item_id:
            return i
    return None


def _load_template(layout, path):
    with open(path, encoding="utf-8") as f:
        doc = QDomDocument()
        doc.setContent(f.read())
    _items, ok = layout.loadFromTemplate(doc, QgsReadWriteContext())
    if not ok:
        raise RuntimeError(f"Could not read layout template:\n{path}")


def _template_maps(layout):
    """Maps A, B, C from a template: by id ('Map A…', 'Map B…', 'Map C…'), else the
    three largest maps (largest = A, then the other two in reading order)."""
    maps = _items_of(layout, QgsLayoutItemMap)
    by_id = {}
    for m in maps:
        key = m.id().strip().lower()
        for letter in "abc":
            if key.startswith(f"map {letter}"):
                by_id[letter] = m
    if len(by_id) == 3:
        return by_id["a"], by_id["b"], by_id["c"]
    if len(maps) >= 3:
        maps.sort(key=lambda m: m.rect().width() * m.rect().height(), reverse=True)
        b, c = sorted(maps[1:3], key=lambda m: (round(_scene_rect(m).top()), _scene_rect(m).left()))
        return maps[0], b, c
    return None


def _setup_map(m, layers, extent, item_id):
    m.setCrs(BNG)
    m.setLayers(layers)
    m.setKeepLayerSet(True)
    m.zoomToExtent(extent)
    m.setId(item_id)
    return m


def _new_map(layout, rect):
    m = QgsLayoutItemMap(layout)
    m.attemptSetSceneRect(rect)
    m.setFrameEnabled(True)
    m.setFrameStrokeWidth(_mm(0.3))
    layout.addLayoutItem(m)
    return m


def _configure_legend(legend, map_item, entries, columns):
    legend.setTitle("")
    legend.setAutoUpdateModel(False)
    legend.setLinkedMap(map_item)
    root = legend.model().rootGroup()
    root.removeAllChildren()
    for lyr, text in entries:
        node = root.addLayer(lyr)
        node.setUseLayerName(False)
        node.setName(text)
        QgsMapLayerLegendUtils.setLegendNodeUserLabel(node, 0, text)
        legend.model().refreshLayerLegend(node)
    legend.setColumnCount(columns)
    legend.setSymbolHeight(3.5)
    legend.setSymbolWidth(5)
    legend.adjustBoxSize()
    legend.refresh()


def build_figure(s: FigureSettings):
    """Build the layout. Returns (layout, warnings)."""
    project = QgsProject.instance()
    warnings = []
    counties_layer = counties.ensure_counties_layer(resolution=s.resolution)

    geoms = _site_geometry(s)
    site_union = QgsGeometry.unaryUnion(geoms)
    centroid = site_union.pointOnSurface()

    county_feat = _find_site_county(counties_layer, site_union)
    county_name = county_feat[counties.name_field(counties_layer)]
    code_field = counties.code_field(counties_layer)
    county_code = county_feat[code_field] if code_field else ""
    e, n = centroid.asPoint().x(), centroid.asPoint().y()
    ngr = None if str(county_code).startswith("N") else os_grid_ref(e, n)  # NI uses the Irish grid

    # The layout draws only from private copies saved to a GeoPackage, so removing
    # the scratch layers from the project can't change the figure.
    gpkg, tag = storage.gpkg_path(), storage.new_tag()
    boundary = storage.persist(_site_boundary_layer(geoms, s.site_name), f"site_boundary_{tag}",
                               f"Figure 1 – site boundary – {s.site_name}", gpkg)
    point = storage.persist(_site_point_layer(centroid, s.site_name), f"site_location_{tag}",
                            f"Figure 1 – site location – {s.site_name}", gpkg)
    site_county = storage.persist(_site_county_layer(counties_layer, county_feat, county_name),
                                  f"site_county_{tag}", f"Figure 1 – site county – {county_name}", gpkg)
    fig_counties = storage.figure_counties(counties_layer, gpkg)
    background = basemaps.basemap(s.basemap)
    _label_in_county_map(fig_counties, counties.name_field(fig_counties), QColor(80, 80, 80))
    _label_in_county_map(point, "'Site'", QColor(200, 0, 0), bold=True, is_expression=True)

    # ---- page: from the template, or a blank page of the chosen size
    layout = QgsPrintLayout(project)
    if s.template_path:
        _load_template(layout, s.template_path)
    else:
        layout.initializeDefaults()
        orientation = (QgsLayoutItemPage.Orientation.Landscape if s.landscape
                       else QgsLayoutItemPage.Orientation.Portrait)
        layout.pageCollection().page(0).setPageSize(s.page_size, orientation)
    layout.setName(_unique_layout_name(f"Figure 1 – {s.site_name}"))
    page_size = layout.pageCollection().page(0).pageSize()
    page_w, page_h = page_size.width(), page_size.height()

    # template text can use [% @fig_title %], [% @fig_site_name %], [% @fig_county %], [% @fig_ngr %]
    for k, v in [("fig_title", s.title), ("fig_site_name", s.site_name),
                 ("fig_county", county_name), ("fig_ngr", ngr or "")]:
        QgsExpressionContextUtils.setLayoutVariable(layout, k, v)

    # ---- where the maps go
    template_maps = _template_maps(layout) if s.template_path else None
    footer_y = None
    if template_maps:
        map_a, map_b, map_c = template_maps
        rect_a, rect_b, rect_c = (_scene_rect(m) for m in template_maps)
    else:
        placeholder = _item_by_id(layout, "figure area") if s.template_path else None
        if placeholder is not None:
            area = _scene_rect(placeholder)
            layout.removeLayoutItem(placeholder)
        else:
            m, title_h, footer_h = 10, 12, 16
            area = QRectF(m, m + title_h, page_w - 2 * m, page_h - 2 * m - title_h - footer_h)
            footer_y = area.bottom() + 3
            if s.template_path:
                warnings.append("The template has no 'Figure area' item or three map items, "
                                "so the maps were placed using the built-in arrangement.")
        rect_a, rect_b, rect_c = _panel_rects(area, area.width() >= area.height())
        map_a, map_b, map_c = (_new_map(layout, r) for r in (rect_a, rect_b, rect_c))

    # ---- extents (all in British National Grid)
    site_bbox = site_union.boundingBox()
    extent_a = _buffered(site_bbox, s.margin_pct / 100.0, min_size=150)

    xform = QgsCoordinateTransform(counties_layer.crs(), BNG, project)
    county_bbox = xform.transformBoundingBox(county_feat.geometry().boundingBox())
    county_bbox.combineExtentWith(site_bbox)
    extent_b = _buffered(county_bbox, 0.06)

    extent_c = _buffered(xform.transformBoundingBox(counties_layer.extent()), 0.02)

    # ---- maps
    _setup_map(map_a, [boundary] + ([background] if background else []), extent_a, "Map A - Site")
    layers_b = [point, boundary, site_county, fig_counties] + (
        [background] if background and s.osm_on_county_map else [])
    _setup_map(map_b, layers_b, extent_b, COUNTY_MAP_ID)
    _setup_map(map_c, [point, site_county, fig_counties], extent_c, "Map C - UK")
    for m in (map_b, map_c):
        m.setBackgroundColor(QColor(214, 230, 242))  # sea

    # ---- title: template 'Title' label, else (built-in layout) a title above the maps
    title_item = _item_by_id(layout, "title") if s.template_path else None
    if isinstance(title_item, QgsLayoutItemLabel):
        title_item.setText(s.title)
    elif not s.template_path:
        _add_label(layout, s.title, 10, 9, size=14, bold=True, w=page_w - 20, h=9)

    # ---- panel captions
    caption_a = f"A. {s.site_name}" + (f"  (NGR {ngr})" if ngr else "")
    _add_label(layout, caption_a, rect_a.left() + 2, rect_a.top() + 2, size=8, bold=True, background=True)
    _add_label(layout, f"B. {county_name}", rect_b.left() + 2, rect_b.top() + 2, size=8, bold=True, background=True)
    _add_label(layout, "C. United Kingdom", rect_c.left() + 2, rect_c.top() + 2, size=8, bold=True, background=True)

    # ---- scale bars & north arrow
    _add_scalebar(layout, map_a, rect_a.left() + 3, rect_a.bottom() - 3)
    _add_scalebar(layout, map_b, rect_b.left() + 2, rect_b.bottom() - 2)

    arrow = QgsLayoutItemPicture(layout)
    arrow.setPicturePath(NORTH_ARROW)
    layout.addLayoutItem(arrow)
    arrow.attemptSetSceneRect(QRectF(rect_a.right() - 14, rect_a.top() + 3, 10, 14))
    arrow.setLinkedMap(map_a)
    arrow.setBackgroundEnabled(True)
    arrow.setBackgroundColor(QColor(255, 255, 255, 200))

    # ---- legend: template legend if there is one, else in the footer / inside map A
    entries = [(boundary, "Site boundary"), (point, "Site location"),
               (site_county, county_name), (fig_counties, "Counties / unitary authorities")]
    template_legends = _items_of(layout, QgsLayoutItemLegend) if s.template_path else []
    if template_legends:
        _configure_legend(template_legends[0], map_a, entries, template_legends[0].columnCount())
    else:
        legend = QgsLayoutItemLegend(layout)
        layout.addLayoutItem(legend)
        if footer_y is not None:
            _configure_legend(legend, map_a, entries, 2)
            legend.attemptMove(QgsLayoutPoint(10, footer_y))
        else:
            _configure_legend(legend, map_a, entries, 1)
            legend.setBackgroundEnabled(True)
            legend.setBackgroundColor(QColor(255, 255, 255, 230))
            legend.setFrameEnabled(True)
            legend.setFrameStrokeWidth(_mm(0.2))
            legend.adjustBoxSize()
            legend.attemptMove(QgsLayoutPoint(rect_a.right() - legend.rect().width() - 3,
                                              rect_a.bottom() - legend.rect().height() - 3))

    # ---- credits: template 'Credits' label, footer, or inside map C
    credits = " ".join(filter(None, [basemaps.credit(s.basemap), counties.ATTRIBUTION]))
    credits_item = _item_by_id(layout, "credits") if s.template_path else None
    if isinstance(credits_item, QgsLayoutItemLabel):
        credits_item.setText(credits)
    elif footer_y is not None:
        _add_label(layout, credits, page_w * 0.55, footer_y, size=6, w=page_w * 0.45 - 10, h=12)
    else:
        label = _add_label(layout, credits, rect_c.left() + 1, rect_c.bottom() - 9, size=5,
                           w=rect_c.width() - 2, h=8)
        label.setBackgroundEnabled(True)
        label.setBackgroundColor(QColor(255, 255, 255, 200))

    project.layoutManager().addLayout(layout)
    return layout, warnings
