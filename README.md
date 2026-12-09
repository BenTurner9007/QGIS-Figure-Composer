# Figure 1 Composer (QGIS plugin)

Builds archaeological report figures as QGIS print layouts.

## Figure 1: site location

Builds a standard **"Figure 1: Site location"** print layout in one go:

- **A** – the site boundary over OpenStreetMap
- **B** – the site within its county / unitary authority
- **C** – the site within the UK

County and unitary authority boundaries (ONS, December 2025) are downloaded from the
ONS Open Geography Portal as a scratch layer. The plugin finds the county that contains
your site boundary and composes the three-panel figure.

Requires QGIS 3.30 or later (Qt6 / QGIS 4 ready).

## Trench figures

Builds **one numbered figure per trench** (Figure 2, 3, 4 … by default), each its own print layout:

- **Main map** centred on the trench, with the trench filled, other trenches outlined and
  trench IDs labelled. OpenStreetMap behind it is optional. Scale is rounded up to a
  standard scale (1:100, 1:200 …), fitted exactly, or fixed (1:50 to 1:1000).
- **Minimap** showing the site boundary and all trenches over OpenStreetMap, with a red
  box marking the area the main map shows.
- Title, scale text, scale bar, north arrow, legend and credits.

Trenches are ordered by the chosen ID field in natural order (T2 before T10). The title
pattern can use `{n}` (figure number), `{trench}` and `{site}`. Each figure can also be
exported to PDF in one go.

Trench layouts can use templates too: map items with ids `Main map` and `Minimap`
(or just the two largest maps), or a `Figure area` item, plus `Title`, `Credits` and a
legend as for Figure 1. Labels can use `[% @fig_number %]`, `[% @fig_trench %]`,
`[% @fig_title %]`, `[% @fig_site_name %]`.

## Install

1. Zip the plugin folder so the zip contains `figure1_composer/` at its root:

   ```bash
   git archive --format=zip --output=figure1_composer.zip HEAD figure1_composer
   ```

   (Or zip the `figure1_composer` folder by hand.)
2. In QGIS: **Plugins › Manage and Install Plugins › Install from ZIP**, pick the zip.
3. Tick *Show also experimental plugins* if it does not appear (the plugin is flagged experimental).

For development, you can instead copy or symlink `figure1_composer/` into your QGIS
profile's `python/plugins/` folder and reload it with the *Plugin Reloader* plugin.

## Use

- **Plugins › Figure 1 Composer › Compose Figure 1 (site location)…** opens the dialog.
- **Compose trench figures (one per trench)…** opens the trench dialog.
- **Load UK county boundaries (scratch layer)** downloads the counties on demand.

The layers each figure draws from are written to a GeoPackage
(`<project>_figure1.gpkg` beside a saved project) and loaded as hidden project layers,
so removing scratch layers cannot blank a layout.

## Layout templates (Figure 1)

The figure can be built on a print layout template (`.qpt`). Templates are found in:

- `figure1_composer/templates/` (shipped with the plugin)
- your QGIS profile's `composer_templates/` folder
- any template folders set in QGIS options

Template conventions (all optional):

- Three map items with ids `Map A`, `Map B`, `Map C` (or just the three largest maps)
  are filled with the site / county / UK maps.
- Otherwise an item with id `Figure area` (e.g. a rectangle) marks where the three maps go.
  It is removed and the maps are laid out edge to edge inside it.
- A label with id `Title` receives the figure title, one with id `Credits` the data credits.
- The first legend item is filled with the figure's legend.
- Any label can use `[% @fig_title %]`, `[% @fig_site_name %]`, `[% @fig_county %]`, `[% @fig_ngr %]`.

## Data credits

County boundaries: Office for National Statistics, Open Government Licence v3.0.
Contains OS data © Crown copyright and database right 2025.
Background mapping: © OpenStreetMap contributors.
