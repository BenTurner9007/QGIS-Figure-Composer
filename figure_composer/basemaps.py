"""Background mapping (XYZ tiles) shared by both figure tools."""

from qgis.core import QgsHueSaturationFilter, QgsProject, QgsRasterLayer

from . import storage

BASEMAP_KEY = "figure1_composer/basemap"

OSM_URL = "https://tile.openstreetmap.org/{z}/{x}/{y}.png"
ESRI_URL = "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}"
OSM_CREDIT = "Basemap © OpenStreetMap contributors."
ESRI_CREDIT = "Imagery © Esri, Maxar, Earthstar Geographics and the GIS User Community."

# key: (label, tile url, zmax, greyscale, brightness, contrast, credit)
BASEMAPS = {
    "osm": ("OpenStreetMap (colour)", OSM_URL, 19, False, 0, 0, OSM_CREDIT),
    "osm_grey": ("OpenStreetMap (greyscale)", OSM_URL, 19, True, 0, 0, OSM_CREDIT),
    "osm_light": ("OpenStreetMap (light grey)", OSM_URL, 19, True, 40, -40, OSM_CREDIT),
    "imagery": ("Satellite imagery (Esri World Imagery)", ESRI_URL, 19, False, 0, 0, ESRI_CREDIT),
    "imagery_grey": ("Satellite imagery (greyscale)", ESRI_URL, 19, True, 0, 0, ESRI_CREDIT),
    "none": ("None", None, 0, False, 0, 0, ""),
}


def basemap(key):
    """Private XYZ layer for one of BASEMAPS, shared by every figure that uses it."""
    if key not in BASEMAPS or BASEMAPS[key][1] is None:
        return None
    for lyr in QgsProject.instance().mapLayers().values():
        if lyr.customProperty(BASEMAP_KEY) == key:
            return lyr
    label, url, zmax, grey, brightness, contrast, _credit = BASEMAPS[key]
    layer = QgsRasterLayer(f"type=xyz&url={url}&zmax={zmax}&zmin=0", f"Figure Composer – {label}", "wms")
    if not layer.isValid():
        raise RuntimeError(f"Could not create the {label} layer.")
    if grey:
        layer.hueSaturationFilter().setGrayscaleMode(QgsHueSaturationFilter.GrayscaleMode.GrayscaleLuminosity)
    if brightness or contrast:
        layer.brightnessFilter().setBrightness(brightness)
        layer.brightnessFilter().setContrast(contrast)
    layer.setCustomProperty(BASEMAP_KEY, key)
    return storage._add_private(layer)


def credit(*keys):
    """Credits for the given BASEMAPS keys, each source once."""
    return " ".join(dict.fromkeys(BASEMAPS[k][6] for k in keys if k in BASEMAPS and BASEMAPS[k][6]))
