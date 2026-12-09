"""Keep the layers a figure draws from out of the user's way.

Each figure's layers are written to a GeoPackage and loaded back as *private*
project layers: they are saved with the project but never shown in the Layers
panel, so removing the scratch layers (or closing the project) can't blank a layout.
"""

import os
import uuid

from qgis.core import (
    QgsApplication, QgsMapLayer, QgsProject, QgsRasterLayer, QgsVectorFileWriter, QgsVectorLayer,
)

from . import counties

ROLE_FIGURE = "figure"
COUNTIES_TABLE = "uk_counties"
COUNTIES_GPKG_KEY = "figure1_composer/counties_gpkg"
OSM_URI = "type=xyz&url=https://tile.openstreetmap.org/{z}/{x}/{y}.png&zmax=19&zmin=0"


def gpkg_path():
    """<project>_figure1.gpkg beside a saved project, else a GeoPackage in the QGIS profile."""
    project = QgsProject.instance()
    if project.fileName():
        return os.path.join(project.absolutePath(), f"{project.baseName()}_figure1.gpkg")
    folder = os.path.join(QgsApplication.qgisSettingsDirPath(), "figure1_composer")
    os.makedirs(folder, exist_ok=True)
    return os.path.join(folder, "figure1_layers.gpkg")


def new_tag():
    return uuid.uuid4().hex[:8]


def _add_private(layer):
    layer.setFlags(layer.flags() | QgsMapLayer.LayerFlag.Private)
    layer.setCustomProperty(counties.ROLE_KEY, ROLE_FIGURE)
    QgsProject.instance().addMapLayer(layer, False)
    return layer


def _uri(path, table):
    return f"{path}|layername={table}"


def _table_exists(path, table):
    return os.path.exists(path) and QgsVectorLayer(_uri(path, table), "", "ogr").isValid()


def _write(layer, path, table):
    opts = QgsVectorFileWriter.SaveVectorOptions()
    opts.driverName = "GPKG"
    opts.layerName = table
    opts.actionOnExistingFile = (QgsVectorFileWriter.ActionOnExistingFile.CreateOrOverwriteLayer
                                 if os.path.exists(path)
                                 else QgsVectorFileWriter.ActionOnExistingFile.CreateOrOverwriteFile)
    # the ONS 'FID' column would clash with the GeoPackage's own fid
    opts.attributes = [i for i, f in enumerate(layer.fields()) if f.name().lower() != "fid"]
    result = QgsVectorFileWriter.writeAsVectorFormatV3(layer, path, QgsProject.instance().transformContext(), opts)
    if result[0] != QgsVectorFileWriter.WriterError.NoError:
        raise RuntimeError(f"Could not save '{table}' to {path}:\n{result[1]}")


def persist(layer, table, name, path):
    """Write a (memory) layer to the GeoPackage and return it as a styled, private project layer."""
    _write(layer, path, table)
    out = QgsVectorLayer(_uri(path, table), name, "ogr")
    if not out.isValid():
        raise RuntimeError(f"Could not load '{table}' from {path}")
    out.setRenderer(layer.renderer().clone())
    return _add_private(out)


def figure_counties(counties_layer, path):
    """Private copy of the counties, shared by every figure that uses this GeoPackage."""
    key = os.path.normcase(os.path.abspath(path))
    for lyr in QgsProject.instance().mapLayers().values():
        if lyr.customProperty(COUNTIES_GPKG_KEY) == key:
            return lyr
    if not _table_exists(path, COUNTIES_TABLE):
        _write(counties_layer, path, COUNTIES_TABLE)
    out = QgsVectorLayer(_uri(path, COUNTIES_TABLE), "Figure 1 – UK counties", "ogr")
    out.setRenderer(counties_layer.renderer().clone())
    out.setAttribution(counties.ATTRIBUTION)
    out.setCustomProperty(COUNTIES_GPKG_KEY, key)
    return _add_private(out)


def figure_osm():
    """Private OpenStreetMap layer for map A."""
    for lyr in QgsProject.instance().mapLayers().values():
        if lyr.customProperty(counties.ROLE_KEY) == ROLE_FIGURE and isinstance(lyr, QgsRasterLayer):
            return lyr
    layer = QgsRasterLayer(OSM_URI, "Figure 1 – OpenStreetMap", "wms")
    if not layer.isValid():
        raise RuntimeError("Could not create the OpenStreetMap XYZ layer.")
    return _add_private(layer)
