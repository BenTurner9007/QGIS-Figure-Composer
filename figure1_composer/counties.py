"""Download UK counties & unitary authorities from the ONS Open Geography Portal
into a scratch (memory) polygon layer."""

import json
import re

from qgis.PyQt.QtCore import QUrl, QUrlQuery
from qgis.PyQt.QtNetwork import QNetworkRequest
from qgis.core import (
    QgsBlockingNetworkRequest, QgsFeature, QgsFillSymbol, QgsJsonUtils, QgsProject,
    QgsSingleSymbolRenderer, QgsVectorLayer,
)

SERVICE = ("https://services1.arcgis.com/ESMARspQHYMw9BZ9/arcgis/rest/services/"
           "Counties_and_Unitary_Authorities_December_2025_Boundaries_UK_{res}/FeatureServer/0/query")

RESOLUTIONS = {
    "BGC": "Generalised, 20 m (recommended, ~13 MB)",
    "BUC": "Ultra-generalised, 500 m (fast, ~1.5 MB)",
}

ROLE_KEY = "figure1_composer/role"
ROLE_COUNTIES = "counties"
PAGE_SIZE = 100

ATTRIBUTION = ("Source: Office for National Statistics licensed under the Open Government Licence v3.0. "
               "Contains OS data © Crown copyright and database right 2025.")


def find_counties_layer():
    for layer in QgsProject.instance().mapLayers().values():
        if layer.customProperty(ROLE_KEY) == ROLE_COUNTIES:
            return layer
    return None


def name_field(layer):
    """The CTYUAyyNM field holding the county / UA name."""
    for f in layer.fields():
        if re.fullmatch(r"CTYUA\d{2}NM", f.name()):
            return f.name()
    return layer.fields()[0].name()


def code_field(layer):
    for f in layer.fields():
        if re.fullmatch(r"CTYUA\d{2}CD", f.name()):
            return f.name()
    return None


def _get_json(url):
    req = QgsBlockingNetworkRequest()
    err = req.get(QNetworkRequest(QUrl(url)), forceRefresh=True)
    if err != QgsBlockingNetworkRequest.ErrorCode.NoError:
        raise RuntimeError(req.errorMessage())
    text = bytes(req.reply().content()).decode("utf-8")
    data = json.loads(text)
    if "error" in data:
        raise RuntimeError(data["error"].get("message", str(data["error"])))
    return text, data


def download_counties(resolution="BGC"):
    """Page through the ONS feature service and return a memory layer in EPSG:27700."""
    fields = None
    features = []
    offset = 0
    while True:
        query = QUrlQuery()
        for k, v in [("where", "1=1"), ("outFields", "*"), ("outSR", "27700"), ("f", "geojson"),
                     ("orderByFields", "FID"), ("resultOffset", str(offset)),
                     ("resultRecordCount", str(PAGE_SIZE))]:
            query.addQueryItem(k, v)
        url = QUrl(SERVICE.format(res=resolution))
        url.setQuery(query)
        text, data = _get_json(url.toString())

        if fields is None:
            fields = QgsJsonUtils.stringToFields(text)
        page = QgsJsonUtils.stringToFeatureList(text, fields)
        features.extend(page)
        offset += len(page)
        if len(page) < PAGE_SIZE and not data.get("properties", {}).get("exceededTransferLimit"):
            break
        if not page:
            break

    if not features:
        raise RuntimeError("The ONS service returned no features.")

    layer = QgsVectorLayer("MultiPolygon?crs=EPSG:27700",
                           "UK counties & unitary authorities (ONS Dec 2025)", "memory")
    dp = layer.dataProvider()
    dp.addAttributes(fields.toList())
    layer.updateFields()

    out = []
    for f in features:
        g = f.geometry()
        g.convertToMultiType()
        nf = QgsFeature(layer.fields())
        nf.setGeometry(g)
        nf.setAttributes(f.attributes())
        out.append(nf)
    dp.addFeatures(out)
    layer.updateExtents()

    layer.setRenderer(QgsSingleSymbolRenderer(QgsFillSymbol.createSimple({
        "color": "242,242,240,255", "outline_color": "140,140,140,255", "outline_width": "0.15",
    })))
    layer.setCustomProperty(ROLE_KEY, ROLE_COUNTIES)
    layer.setAttribution(ATTRIBUTION)
    return layer


def ensure_counties_layer(resolution="BGC", force_reload=False):
    """Return the counties scratch layer, downloading it (and adding it to the project) if needed."""
    project = QgsProject.instance()
    existing = find_counties_layer()
    if existing and not force_reload:
        return existing

    layer = download_counties(resolution)
    if existing:
        project.removeMapLayer(existing.id())
    project.addMapLayer(layer, False)
    project.layerTreeRoot().insertLayer(0, layer)
    return layer
