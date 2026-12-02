# Settings tab with requirement checks

## Why

A broken environment (missing package, `python3-gdal` newer than the `libgdal` QGIS links) made every
fetch fail with an opaque GDAL error. The plugin should show what it needs, what it found, and where,
and keep its few settings in one place.

## Goals

- A **Settings** tab in the dock: settings at the top, requirement checks below.
- Reachable even when required packages are missing.
- A copyable plain-text report to paste into an issue.

Non-goals: a cache, fixing the environment from the plugin (no installs, no downgrades), a QGIS
Options page (possible later with the same checks module). No catalog check: the Forecast tab already
loads the catalog in a task, reports the error and has Reload catalog.

## Approaches

- **A. Dock tab** (picked): checks where fetches fail; without packages, the message bar opens a bare
  checks dock.
- B. Page in QGIS Options: conventional place, but far from the failure and not shown on breakage.
- C. Separate dialog from the menu: one more window, disconnected from the dock.

## Design

Dock becomes a `QTabWidget`: **Forecast** (current form, minus Styles) and **Settings**.

Settings, stored with `QgsSettings` under `wxforecast/`:
- **Styles file**: moved from the Forecast form, same behaviour (`style.py`).
- **Default model**: picked when the dock opens. Disabled when the catalog is not loaded.
- **Language**: Auto (QGIS locale, today), English, French. `i18n.tr` reads it; applies after a plugin
  reload or restart (said next to the combo).

Checks, each a row with status (ok / error), name, found value and a hint when not ok. Only checks
that can fail get a row:
- `icechunk`, `zarr`, `pmtiles`: installed version against `requirements.txt` minimums, rendered from
  the same function as `missing_packages()`.
- GDAL bindings: a 4x4 MEM `WriteArray` (the call `geotiff.py` makes) alone sets the status; the `osgeo`
  and loaded `libgdal` versions are shown as found text only. On error, the hint links to the README
  `#troubleshooting` anchor (`HELP_URL` points at `#install`, so this needs its own URL).

The checks run once when the dock is built (none touches the network). On any error, the dock selects
the Settings tab and calls the existing `_report` (message bar, log, status), so a broken environment
is announced before a fetch fails with an opaque GDAL error.

Button: **Copy report**: the rows plus QGIS, Python, GDAL and Qt versions, whether qpip is
installed, and where `wxforecast` loads from (`find_spec("wxforecast").origin`, no import). No Recheck: no result can change without a plugin reload or a QGIS restart,
and both rebuild the tab.

Packages missing or below their minimum (a zarr 2.x brought by another plugin): `missing_packages()`
reports both, so `classFactory` returns `MissingPackagesPlugin` instead of loading a plugin that fails
later. It keeps its message bar (wording covers "too old" too) and adds a button that opens a bare
`QgsDockWidget` holding only the checks part of `SettingsTab`, so the checks show what to install or
upgrade. No toolbar action. Styles and Default model need the library, so they are not shown there.

## Structure

- `qgis/wxforecast_qgis/__init__.py`: `missing_packages()` reads names and minimums from
  `requirements.txt` and compares them with `importlib.metadata.version` through `packaging.version`,
  replacing the `find_spec` test. `REQUIRED` goes: `requirements.txt` is the only list.
- `qgis/wxforecast_qgis/checks.py`: pure functions returning `Check(name, status, found, hint)`; imports
  only stdlib, `importlib.metadata`, `packaging`, `osgeo` and `numpy` (for the probe; QGIS ships it);
  never the required packages. Unit tested without QGIS (versions and parsing faked).
- `qgis/wxforecast_qgis/settings_tab.py`: the tab widget; importable without the required packages
  (`dock.py` is not), so the bare checks dock can reuse it. `reload_styles` stays on the dock and the
  `styles_widget` attribute name is kept.
- `dock.py`, `missing.py`, `i18n.py`, `style.py`: wiring; French strings for every new text.
- `qgis/smoke_test.py`: covers the tab, including the bare checks dock.
- `qgis/README.md`: the intro ("following the QGIS language") gains the Language setting; the Install
  line "the plugin only shows a message saying what is missing" becomes the Settings tab.

## Left to the builder

Exact layout and icons, report format.
