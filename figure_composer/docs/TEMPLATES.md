# Making your own layout templates

Figure Composer can build its figures on your own QGIS print layout template (`.qpt`),
so the output matches your company's house style. A template supplies the page, the
border, title block, logos and fixed text. The plugin then fills in the maps, title,
key and credits.

This guide covers both tools:

- [Figure 1: site location](#figure-1-site-location-templates) (three maps)
- [Trench figures](#trench-figure-templates) (main map + minimap)

Everything is optional. A template with none of the items below still works: the plugin
falls back to its built-in arrangement and tells you so in the message bar.

---

## Quick start

1. **Start from something that works.** Build a figure with the plugin (or with the
   shipped trench template), then open it in the Layout Designer.
2. **Restyle it.** Move and resize the maps, add your border, logo, title block and any
   fixed text. Keep the **Item IDs** described below.
3. **Save it as a template.** In the Layout Designer: **Layout › Save as Template…**
4. **Put it where the plugin looks** (see [Where templates go](#where-templates-go)), or
   pick it with **Browse for a .qpt template…** in the dialog.
5. **Choose it in the dialog** under *Layout template*. The plugin remembers your last choice.

---

## Item IDs: how the plugin finds things

The plugin finds items by their **Item ID**. To set one, select the item in the Layout
Designer, open **Item Properties**, and type it in the **Item ID** box at the top.

- IDs are **not case-sensitive** and surrounding spaces are ignored (`Title`, `title` and
  ` TITLE ` all match).
- Map IDs only need to **start with** the given text, so `Map A`, `Map A - Site` and
  `map a (site)` all count as map A.

## Template variables

Any label in a template can show figure details with QGIS expressions. Type these
straight into the label text:

| Variable | Figure 1 | Trench figures | Example output |
|---|---|---|---|
| `[% @fig_title %]` | ✔ | ✔ | Figure 2: Trench T1 |
| `[% @fig_site_name %]` | ✔ | ✔ | Land off High Street, Anytown |
| `[% @fig_county %]` | ✔ | | Leicestershire |
| `[% @fig_ngr %]` | ✔ | | SK 12345 67890 |
| `[% @fig_number %]` | | ✔ | 2 |
| `[% @fig_trench %]` | | ✔ | T1 |

Other useful expressions:

- Today's date: `[% format_date(now(), 'dd/MM/yyyy') %]`
- Main map scale (trench figures): `1:[% format_number(item_variables('Main map')['map_scale'], 0) %]`

---

## Figure 1: site location templates

### Items the plugin uses

| Item | Item ID | What the plugin does |
|---|---|---|
| Map | starts with `Map A` | Site boundary over OpenStreetMap |
| Map | starts with `Map B` | Site within its county |
| Map | starts with `Map C` | Site within the UK |
| Label | `Title` | Text replaced with the figure title |
| Label | `Credits` | Text replaced with the data credits (OSM, ONS, OS) |
| Legend | *(any; the first one found)* | Filled with the figure's key, linked to map A |

### Where the maps go (in order of preference)

1. **Three maps with IDs `Map A`, `Map B`, `Map C`.** Each is used where you put it.
2. **Any three (or more) maps without those IDs.** The largest becomes map A, and the next
   two become B and C in reading order (top to bottom, then left to right).
3. **An item with ID `Figure area`** (for example a plain rectangle). The plugin removes it
   and lays the three maps out edge to edge inside that space.
4. **None of the above.** The built-in arrangement is used and you get a warning.

### What the plugin adds on top

Leave space for these, or they will sit over your own items:

- A caption in the **top-left corner of each map** ("A. Site name (NGR …)", "B. County", "C. United Kingdom").
- A **scale bar** in the bottom-left corner of maps A and B.
- A **north arrow** in the top-right corner of map A.
- If there is **no legend** in the template, a key in the bottom-right corner of map A.
- If there is **no `Credits` label**, the credits along the bottom of map C.

If the template has no `Title` label, no title is added: put it in your title block with
`[% @fig_title %]` or a `Title` label.

---

## Trench figure templates

The shipped template **Trench - A4 landscape** is a working example. Open it with
**Project › Layout Manager › Create from template** (choose *Specific*, then browse to
`figure_composer/templates/trench/`) and use it as your starting point.

### Items the plugin uses

| Item | Item ID | What the plugin does |
|---|---|---|
| Map | starts with `Main` | Centred on the trench at the chosen scale; shows your trench, site and visible layers |
| Map | starts with `Mini`, `Overview`, `Key` or `Inset` | Site boundary and trenches, with a red box showing the main map's extent |
| Label | `Title` | Text replaced with the figure title (e.g. "Figure 2: Trench T1") |
| Label | `Credits` | Text replaced with the background mapping credits |
| Legend | *(any; the first one found)* | Filled with the key, linked to the main map |

### Where the maps go (in order of preference)

1. **Two maps with IDs `Main map` and `Minimap`.**
2. **Any two (or more) maps without those IDs.** The largest is the main map and the next
   largest is the minimap.
3. **An item with ID `Figure area`.** It is removed and replaced by the built-in
   main map + minimap arrangement inside that space.
4. **None of the above.** The built-in arrangement is used and you get a warning.

### What the plugin adds on top

Keep these corners of the **main map** clear:

- **Top-left:** scale text, e.g. "Scale 1:200 at A4" (the paper size is read from the page).
- **Top-right:** north arrow.
- **Bottom-left:** scale bar.
- If there is **no legend** in the template, a key in the bottom-right corner of the main map.
- If there is **no `Credits` label**, the credits along the bottom of the minimap.

### What the plugin keeps from your template

- The **legend's title and fonts**, and its **column count**. Set these on the legend in
  your template (for example title "Key", 7 pt labels, 3 columns for a wide strip).
- **Map frames, backgrounds and positions.**
- **All other items**: borders, logos, title blocks, fixed text, and any labels using the variables above.

The legend contents are always rebuilt: "Trench location", "Site boundary", then each
visible vector layer with its own symbols.

---

## Where templates go

The dialogs list templates from these folders:

| Folder | Figure 1 | Trench figures |
|---|---|---|
| `figure_composer/templates/` inside the plugin | ✔ | ✔ |
| `figure_composer/templates/trench/` inside the plugin | | ✔ (listed first) |
| Your QGIS profile's `composer_templates/` folder | ✔ | ✔ |
| Folders added in **Settings › Options › Layouts › Layout Paths** | ✔ | ✔ |

- To find your profile folder, use **Settings › User Profiles › Open Active Profile Folder**.
  Templates saved there survive plugin updates. Files inside the plugin folder are
  replaced when the plugin is updated.
- Your templates show up in **both** dialogs, so name them clearly, for example
  `Trench - Company A3 portrait` and `Figure 1 - Company A4`.
- A shared network folder added under **Layout Paths** lets a whole team use the same templates.

---

## Tips and troubleshooting

- **Maps come out tiny or missing.** Give every map in the template a real extent before
  saving: zoom it to anything. A map saved with an empty extent can load with no size.
  The plugin replaces the extent anyway.
- **"The template has no 'Figure area' item…" warning.** The plugin couldn't find enough
  maps or a `Figure area`. Check the Item IDs.
- **The title doesn't change.** The label's Item ID must be `Title`, and it must be a
  label item, not a shape or a picture.
- **The key overflows the page.** Set smaller legend fonts or more columns on the legend
  in the template. The plugin keeps those settings.
- **Page size.** A template sets its own page size and orientation, so the dialog's
  *Page* options are greyed out when a template is selected.
