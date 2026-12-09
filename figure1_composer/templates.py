"""Find print layout templates (.qpt) the figure can be built on.

Template conventions (all optional):
  * three map items with ids 'Map A', 'Map B', 'Map C' (or just the three largest maps)
    are filled with the site / county / UK maps;
  * otherwise an item with id 'Figure area' (e.g. a rectangle) marks where the three
    maps go - it is removed and the maps are laid out edge to edge inside it;
  * a label with id 'Title' receives the figure title, one with id 'Credits' the data credits;
  * the first legend item is filled with the figure's legend;
  * any label can use [% @fig_title %], [% @fig_site_name %], [% @fig_county %], [% @fig_ngr %].
"""

import glob
import os

from qgis.core import QgsApplication, QgsSettings

PLUGIN_TEMPLATES = os.path.join(os.path.dirname(__file__), "templates")


def template_dirs():
    dirs = [PLUGIN_TEMPLATES, os.path.join(QgsApplication.qgisSettingsDirPath(), "composer_templates")]
    extra = QgsSettings().value("core/Layout/searchPathsForTemplates", [])
    if isinstance(extra, str):
        extra = [extra]
    dirs.extend(extra or [])
    return dirs


def find_templates():
    """[(display name, path)] for every .qpt in the plugin, user and configured template folders."""
    seen, out = set(), []
    for d in template_dirs():
        for path in sorted(glob.glob(os.path.join(d, "*.qpt"))):
            norm = os.path.normcase(os.path.abspath(path))
            if norm not in seen:
                seen.add(norm)
                out.append((os.path.splitext(os.path.basename(path))[0], path))
    return out
