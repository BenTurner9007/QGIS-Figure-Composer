# Figure Composer: user guide

Figure Composer builds report figures as QGIS print layouts. It has two tools, both under
**Plugins › Figure Composer**:

- **[Figure 1: site location](#figure-1-site-location)**: one three-panel location figure for the site.
- **[Trench figures](#trench-figures)**: one numbered figure for every trench.

Each figure is an ordinary print layout. You can open it in the Layout Designer, tweak it,
and export it like any other layout.

To install the plugin, see the [README](https://github.com/BenTurner9007/QGIS-Figure-Composer#install). To make your own layout
templates, see [TEMPLATES.md](TEMPLATES.md).

---

## Before you start

- **Save your project first.** Figure 1 writes the layers it draws to a GeoPackage beside
  the project (`<project name>_figure1.gpkg`). If the project isn't saved yet, the
  GeoPackage goes in your QGIS profile folder instead.
- **Internet access is needed** for the background mapping (OpenStreetMap or imagery
  tiles) and for the first download of UK county boundaries.
- **Any CRS is fine.** Your layers are reprojected on the fly, and all figures are drawn in
  British National Grid (EPSG:27700).
- **Polygons only.** The site boundary and trench layers must be polygon layers.
- **Trench figures need a trench ID field.** The trench layer must have an attribute
  giving each trench's number or letter. See [Get the project ready](#get-the-project-ready).

---

## Figure 1: site location

**Plugins › Figure Composer › Compose Figure 1 (site location)…**

This builds a three-panel figure:

- **A**: the site boundary over your chosen background mapping, captioned with the site name and a
  10-figure OS grid reference
- **B**: the site within its county or unitary authority
- **C**: the site within the UK

### Steps

1. Choose the **Site boundary layer**. If any features are selected, **Use selected
   features only** is ticked for you. Untick it to use the whole layer.
2. Type the **Site name**. If you leave it blank, the layer name is used.
3. Check the **Figure title** (default "Figure 1: Site location").
4. Choose a **Layout template**, or leave it on *None – built-in layout*.
5. With no template, choose the **Page** size (A4 or A3) and orientation.
6. Click **Create layout**. The layout opens in the Layout Designer.

### Options

| Option | What it does |
|---|---|
| Site map padding | Space around the site in map A, as a % of the site's size (default 60%). Very small sites get at least 150 m across. |
| Site map background | Background mapping for map A: OpenStreetMap (colour, greyscale or light grey), satellite imagery (colour or greyscale), or none. The credits follow this choice, so they always name the right source. |
| Show the background mapping behind the county map (B) too | Adds the same background under map B as well as map A. |
| County boundaries | *Generalised, 20 m* (recommended, about 13 MB) or *Ultra-generalised, 500 m* (fast, about 1.5 MB). **Load / reload counties** downloads them now. |

### What happens behind the scenes

- **County boundaries** (ONS, December 2025) are downloaded the first time and added to
  the project as a scratch layer. You can also load them on their own with
  **Plugins › Figure Composer › Load UK county boundaries (scratch layer)**.
- **The county is chosen automatically.** It is the one that overlaps the site most, or
  the nearest one for an offshore site.
- **The grid reference** is taken from a point inside the site. It is left out for sites in
  Northern Ireland, which uses the Irish grid.
- **The figure's layers are hidden.** They are saved to the GeoPackage and kept out of the
  Layers panel, so tidying up your project can't blank the figure.

---

## Trench figures

**Plugins › Figure Composer › Compose trench figures (one per trench)…**

This builds one print layout per trench, numbered in order (Figure 2, Figure 3, …).
Each one has:

- a **main map** centred on the trench, with your own layer styles and labels, plus any
  other layers you have switched on
- a **minimap** showing the site boundary and all trenches, with a red box marking the area
  the main map shows
- a key, scale text, scale bar, north arrow, title and credits

### Get the project ready

> **Required: a trench ID attribute.** The trench layer **must** have an attribute
> (field) that holds each trench's number or letter, for example a field `Trench` with
> values `1`, `2`, `3` or `T1`, `T2`, `A`, `B`. The plugin uses it to **name, title,
> number and order** the figures. Fill it in for every trench before you start.
> Without it, figures fall back to QGIS's internal feature IDs, which don't match your
> trench numbers.

- **Style the trench and site boundary layers how you want them to print.** The plugin
  uses your symbology and labels exactly as they are. For example, label the trench layer
  with its trench number if you want IDs on the figures.
- **Switch on any other layers you want on the main map**, such as features, sections or
  survey points. Switch off anything you don't want. Layers are drawn in the Layers panel
  order.

### Steps

1. Choose the **Trench layer**.
2. Choose the **Trench ID field**: the attribute that holds each trench's number or
   letter (see *Required: a trench ID attribute* above). The plugin guesses one with
   "trench", "id", "name" or "no" in its name, so **check it is the right field**.
   Figures follow this field in natural order, so T2 comes before T10.
3. Tick **Selected trenches only** to make figures for just the selected trenches. It is
   ticked for you if any are selected. The minimap still shows all trenches.
4. Choose the **Site boundary layer** (optional). If any site features are selected, only
   those are used.
5. Type the **Site name**. It is used in the title pattern and in templates.
6. Set the **First figure number** (default 2). Each trench after it adds one.
7. Check the **Figure title** pattern (default `Figure {n}: Trench {trench}`). You can use
   `{n}` for the figure number, `{trench}` for the trench ID, and `{site}` for the site name.
8. Pick the **scale**, **backgrounds**, **template** and **page** (see the options below).
9. To get PDFs, tick **Also export each figure as a PDF** and choose a **PDF folder**.
10. Click **Create figures**. A message shows how many layouts were made, and the first
    one opens in the Layout Designer. The rest are in **Project › Layout Manager**.

### Options

| Option | What it does |
|---|---|
| Main map scale | **Standard scale** (default) fits the trench, then rounds up to the next standard scale (1:20, 1:50, 1:100, 1:200, 1:250, 1:500, 1:1000 …). **Fit trench exactly** uses whatever scale fits. Or pick a **fixed scale** from 1:50 to 1:1000 so every figure matches. |
| Trench padding | Space around the trench, as a % of its size (default 30%). The view is always at least 10 m across. |
| Show layers switched on in the Layers panel | On by default. Draws every visible layer on the main map, and adds visible vector layers to the key. |
| Main map background | Background mapping under the main map (see the table below). |
| Minimap background | Background mapping under the minimap. |
| Layout template | *Trench - A4 landscape* is selected the first time. Choose *None – built-in layout* to use the page options instead. |
| Page | A4 or A3, landscape or portrait. Only used with no template. |

**Background mapping choices**

| Choice | Notes |
|---|---|
| OpenStreetMap (colour) | Standard OSM tiles |
| OpenStreetMap (greyscale) | OSM converted to grey, so your layers stand out |
| OpenStreetMap (light grey) | Greyscale, brighter and lower contrast, for a quiet background |
| Satellite imagery (Esri World Imagery) | Aerial imagery. Check the Esri terms before using it in client reports. |
| Satellite imagery (greyscale) | Imagery converted to grey |
| None | No background mapping. Use this with your own basemap layer switched on. |

The credits label lists the source of each background you used. The dialog remembers
your last background choices.

### The key

- Your trench layer shows as **Trench location**.
- The site boundary layer shows as **Site boundary**.
- Each visible vector layer follows, with its own name and symbols. Raster layers
  (basemaps, orthophotos) are left out of the key.

---

## After the figures are built

- **Every figure can be edited.** Open it from **Project › Layout Manager**. Changes you
  make to one layout don't affect the others.
- **Trench figures use your live layers.** If you restyle a layer afterwards, the figures
  update too. Export them once you are happy.
- **Re-running is safe.** New layouts get a suffix such as "Figure 2 – Trench T1 (2)", so
  nothing is overwritten. Delete old versions in the Layout Manager.
- **Exporting more later:** in the Layout Manager, select the layouts and use the
  Layout Designer's export, or re-run the trench tool with the PDF option ticked.

---

## Troubleshooting

| Problem | What to do |
|---|---|
| *"… has no features with geometry"* / *"… has no trenches with geometry"* | The layer (or your selection) is empty, or the features have no shapes. Check the layer and untick the "selected only" option. |
| *"Could not download county boundaries"* | Check your internet connection or proxy settings (**Settings › Options › Network**). Try the 500 m version. |
| Background mapping is blank | Tiles need internet access. Zoom in the Layout Designer to force a refresh, or choose another background. |
| Figures are titled with odd numbers (e.g. "Trench 17") that aren't your trench numbers | The wrong **Trench ID field** is chosen, or the field is empty for some trenches. Pick the field that holds your trench numbers and fill in any blanks. |
| A layer is missing from the trench figures | It must be switched on in the Layers panel when you click **Create figures**, and the option to show visible layers must be ticked. |
| A layer appears twice | Your own copy of the trench or site layer is switched on. The plugin already draws the chosen trench and site layers, so switch off any duplicates. |
| *"The template has no 'Figure area' item…"* | The template is missing the expected map IDs. See [TEMPLATES.md](TEMPLATES.md). |
| Two "Figure" menus after an update | Uninstall the old "Figure 1 Composer" plugin in **Plugins › Manage and Install Plugins**. |
