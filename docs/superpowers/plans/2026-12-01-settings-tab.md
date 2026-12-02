# Settings Tab Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A Settings tab in the Weather Forecast dock with three settings (Styles file, Default model, Language) and four requirement checks, plus a bare checks dock reachable from the missing-packages message bar.

**Architecture:** `checks.py` is a pure module (no QGIS, no relative imports, never imports the required packages) that both `missing_packages()` and the UI use. `settings_tab.py` holds the Qt widgets and is importable without the required packages; `dock.py` (which needs them) embeds it as a tab, `missing.py` embeds only its checks widget.

**Tech Stack:** Python 3.12+, PyQGIS (QGIS 3.40 to 4.x, Qt5/Qt6 via `qgis.PyQt`), pytest, ruff.

**Spec:** `docs/superpowers/specs/2026-12-01-settings-tab-design.md`

## Global Constraints

- Never use em dashes anywhere: code, strings, comments, commit messages, French translations (`tests/test_i18n.py` enforces it for French).
- No comments unless a hidden constraint; one terse line when warranted.
- Every `tr("...")` literal gets an entry in `i18n.FRENCH`, and no dead keys (`tests/test_i18n.py`). `tr()` takes a literal only.
- Settings keys under `wxforecast/`: `wxforecast/styles` (exists), `wxforecast/default_model`, `wxforecast/language` (`""` auto, `"en"`, `"fr"`).
- `requirements.txt` is the only list of required packages and minimums (`icechunk>=2.3`, `zarr>=3.1`, `pmtiles>=3.8`).
- Version comparison: a tuple of ints parsed from the leading `\d+(\.\d+)*`, not `packaging` (not guaranteed in the Python bundled with QGIS on Windows/macOS). Deviation from the spec, which allowed `packaging`.
- Commit messages: the change and its reason only; no `Co-Authored-By`, no tool attribution.
- Line length 110 (`ruff`); `make lint`, `make test`, `make smoke` must pass at the end of every task.
- Work on branch `settings-tab` from `master`.

## Review Focus

1. A required package importable but without dist-info metadata (vendored on `sys.path` by another plugin): today `find_spec` accepts it; must stay accepted (ok, found `"unknown version"`), not reported missing. Test in Task 1.
2. Pre-release or local versions (`3.1.0rc1`, `3.8.0+local`) and two-digit parts (`1.10` vs `1.9`) compare numerically. Test in Task 1.
3. `osgeo` itself not importable, or the probe raising anything (not only `RuntimeError`): the GDAL row is an error, the checks never crash the dock. Test in Task 1.
4. A saved default model that is no longer in the catalog: falls back to `DEFAULT_MODEL`, then the first model. Test in Task 3 (smoke).
5. Language set to French while QGIS runs in English (and the reverse): `tr` follows the setting. Test in Task 2.

---

### Task 0: Branch and pending docs

**Files:**
- Commit: `qgis/README.md` (Troubleshooting section already written), `docs/superpowers/specs/2026-12-01-settings-tab-design.md`, this plan.

- [ ] **Step 1:** `git switch -c settings-tab`
- [ ] **Step 2: Commit**

```bash
git add qgis/README.md docs/superpowers
git commit -m "Document the GDAL bindings mismatch and design the Settings tab"
```

### Task 1: Pure requirement checks, used by `missing_packages()`

**Files:**
- Create: `qgis/wxforecast_qgis/checks.py`
- Modify: `qgis/wxforecast_qgis/__init__.py:1-27` (drop `REQUIRED` and `find_spec`)
- Test: `tests/test_checks.py` (load `checks.py` with `importlib.util.spec_from_file_location`, as `tests/test_i18n.py` does)

**Interfaces:**
- Produces, in `checks.py`:
  - `class Check(NamedTuple): name: str; ok: bool; found: str; problem: str | None` where `problem` is `None`, `"missing"`, `"too_old"` or `"gdal"`. No user-facing prose in this module: the UI translates `problem`.
  - `REQUIREMENTS: Path` = `Path(__file__).parent / "requirements.txt"`
  - `parse_version(text: str) -> tuple[int, ...]`
  - `requirements(path: Path = REQUIREMENTS) -> list[tuple[str, str]]`: `(name, minimum)` from `name>=minimum` lines, whitespace tolerated, blank and `#` lines skipped.
  - `package_checks(reqs: list[tuple[str, str]], version_of=importlib.metadata.version, spec_of=importlib.util.find_spec) -> list[Check]`
  - `gdal_check(probe: Callable[[], str] | None = None) -> Check`: `probe` returns the found text (`"osgeo X, libgdal Y"`) or raises; default probe imports `osgeo.gdal` and `numpy`, creates a 4x4 Float32 MEM dataset and calls `WriteArray(numpy.zeros((4, 4), numpy.float32))` on band 1.
  - `run_all() -> list[Check]`: `package_checks(requirements()) + [gdal_check()]`
  - `report(checks: list[Check], environment: dict[str, str]) -> str`: plain text, one `key: value` line per environment entry, then one line per check `OK|ERROR name: found (problem)`.
- Produces, in `__init__.py`: `missing_packages() -> list[str]` = names of failing `package_checks(requirements())`. Callers unchanged (`classFactory`, `qgis/zip_check.py`).

- [ ] **Step 1: Write the failing tests** in `tests/test_checks.py`:

```python
def test_parse_version():
    assert checks.parse_version("3.1.2") == (3, 1, 2)
    assert checks.parse_version("3.1.0rc1") == (3, 1, 0)
    assert checks.parse_version("3.8.0+local") == (3, 8, 0)
    assert checks.parse_version("1.10") > checks.parse_version("1.9")

def test_requirements(tmp_path):
    path = tmp_path / "requirements.txt"
    path.write_text("icechunk>=2.3\n# comment\n\nzarr >= 3.1\n")
    assert checks.requirements(path) == [("icechunk", "2.3"), ("zarr", "3.1")]
    assert [name for name, _ in checks.requirements()] == ["icechunk", "zarr", "pmtiles"]

def test_package_checks():
    versions = {"icechunk": "2.4.0", "zarr": "2.18.0"}
    def version_of(name):
        if name not in versions:
            raise importlib.metadata.PackageNotFoundError(name)
        return versions[name]
    reqs = [("icechunk", "2.3"), ("zarr", "3.1"), ("pmtiles", "3.8"), ("vendored", "1.0")]
    spec_of = lambda name: object() if name == "vendored" else None
    assert checks.package_checks(reqs, version_of, spec_of) == [
        checks.Check("icechunk", True, "2.4.0", None),
        checks.Check("zarr", False, "2.18.0", "too_old"),
        checks.Check("pmtiles", False, "", "missing"),
        checks.Check("vendored", True, "unknown version", None),
    ]

def test_gdal_check():
    assert checks.gdal_check(lambda: "osgeo 3.12.2, libgdal 3.12.2") == checks.Check(
        "GDAL", True, "osgeo 3.12.2, libgdal 3.12.2", None)
    def broken():
        raise RuntimeError("Unhandled version of GDALRasterIOExtraArg")
    failed = checks.gdal_check(broken)
    assert not failed.ok and failed.problem == "gdal" and "GDALRasterIOExtraArg" in failed.found
    def no_osgeo():
        raise ImportError("No module named 'osgeo'")
    assert checks.gdal_check(no_osgeo).problem == "gdal"

def test_report():
    text = checks.report(
        [checks.Check("zarr", False, "2.18.0", "too_old"), checks.Check("GDAL", True, "osgeo 3.12.2", None)],
        {"QGIS": "4.2.3"},
    )
    assert "QGIS: 4.2.3" in text and "ERROR zarr: 2.18.0 (too_old)" in text and "OK GDAL: osgeo 3.12.2" in text
```

- [ ] **Step 2:** `uv run pytest tests/test_checks.py -v`: FAIL (no `checks.py`).
- [ ] **Step 3:** Implement `checks.py` per Interfaces. `gdal_check` catches `Exception` from the probe; found text on error: `f"{error}"` prefixed by the versions when `osgeo` imported.
- [ ] **Step 4:** Rewrite `missing_packages()` in `__init__.py` with `from .checks import package_checks, requirements`; remove `REQUIRED` and the `find_spec` import.
- [ ] **Step 5:** `uv run pytest tests/test_checks.py -v` PASS; `make test lint smoke` PASS.
- [ ] **Step 6: Commit** `git commit -m "Check required package versions against requirements.txt, not just presence"`

### Task 2: Language setting

**Files:**
- Modify: `qgis/wxforecast_qgis/i18n.py:158-162`
- Test: `tests/test_i18n.py`

**Interfaces:**
- Produces, in `i18n.py`: `LANGUAGE_SETTING = "wxforecast/language"`; `effective_locale(setting: str, qgis_locale: str) -> str` (setting if non-empty, else QGIS locale); `tr` uses `effective_locale(QgsSettings().value(LANGUAGE_SETTING, "", type=str), QgsApplication.locale())`.

- [ ] **Step 1: Write the failing test:**

```python
def test_language_setting_overrides_the_qgis_locale():
    assert i18n.effective_locale("", "fr_FR") == "fr_FR"
    assert i18n.effective_locale("fr", "en_US") == "fr"
    assert i18n.effective_locale("en", "fr_FR") == "en"
    assert i18n.translate("Weather forecast", i18n.effective_locale("en", "fr_FR")) == "Weather forecast"
```

- [ ] **Step 2:** `uv run pytest tests/test_i18n.py -v`: FAIL.
- [ ] **Step 3:** Implement per Interfaces (QGIS imports stay inside `tr`).
- [ ] **Step 4:** `make test lint` PASS.
- [ ] **Step 5: Commit** `git commit -m "Add a language setting that overrides the QGIS locale"`

### Task 3: Settings tab in the dock

**Files:**
- Create: `qgis/wxforecast_qgis/settings_tab.py`
- Modify: `qgis/wxforecast_qgis/dock.py` (body layout `:148-162`, styles widgets `:125-134`, `_catalog_loaded` `:240-258`), `qgis/wxforecast_qgis/i18n.py` (French entries)
- Test: `qgis/smoke_test.py` (dock section, after `dock = dock_module.ForecastDock(iface)`)

**Interfaces:**
- Consumes: `checks.Check`, `checks.run_all()`, `checks.report()`; `i18n.LANGUAGE_SETTING`.
- Produces, in `settings_tab.py` (imports only `qgis.*`, `.checks`, `.i18n`; never `wxforecast` nor `dock`):
  - `MODEL_SETTING = "wxforecast/default_model"`; `default_model(fallback: str) -> str`.
  - `TROUBLESHOOTING_URL = "https://github.com/julsbreakdown/qgis_plugin_weather_forecast/blob/master/qgis/README.md#troubleshooting"`
  - `environment() -> dict[str, str]`: QGIS (`Qgis.version()`), Python, GDAL (`osgeo.gdal.__version__` if importable), Qt, qpip (`"installed"`/`"not installed"` via `qgis.utils.plugins`/`available_plugins`), wxforecast (`find_spec("wxforecast").origin` or `"not found"`, no import).
  - `class ChecksWidget(QWidget)`: `__init__(self, checks: list[Check])`; one row per check (name, ok/error icon, found text, translated hint for `problem`: `"missing"` and `"too_old"` say install or upgrade with qpip or pip; `"gdal"` links `TROUBLESHOOTING_URL`); attribute `copy_button` (`tr("Copy report")`) copying `report(checks, environment())` to the clipboard.
  - `class SettingsTab(QWidget)`: `__init__(self, checks: list[Check])`; attributes `styles_widget` (`QgsFileWidget`), `styles_button` (`QToolButton`), `model_combo`, `language_combo` (data `""`, `"en"`, `"fr"`; labels `tr("Auto (QGIS language)")`, `"English"`, `"Français"`; a note `tr("Applies after a plugin reload or a QGIS restart")`), `checks_widget` (`ChecksWidget`). `set_models(models: dict[str, str]) -> None` fills `model_combo` (id to title) and selects `default_model(...)`; changing `model_combo` or `language_combo` saves the setting. `model_combo` disabled until `set_models` is called with a non-empty dict.
- Changes in `dock.py`:
  - Body becomes a `QTabWidget` attribute `tabs`: tab `tr("Forecast")` (current form and buttons and status, minus the Styles row) and tab `tr("Settings")` = `self.settings = SettingsTab(checks.run_all())`.
  - `self.styles_widget = self.settings.styles_widget`, `self.styles_button = self.settings.styles_button`; `reload_styles` stays on the dock, unchanged.
  - `_catalog_loaded`: `self.model_combo.findData(default_model(DEFAULT_MODEL))`, falling back to `DEFAULT_MODEL`, then index 0; then `self.settings.set_models({id: model.title or id ...})`.
  - After building: if any check failed, `self.tabs.setCurrentWidget(self.settings)` and `self._report(tr("Requirements not met: {names}. See the Settings tab.").format(names=...))`.

- [ ] **Step 1: Write the failing smoke assertions** (after the existing catalog wait):

```python
assert [dock.tabs.tabText(i) for i in range(dock.tabs.count())] == ["Forecast", "Settings"]
rows = dock.settings.checks_widget
assert dock.tabs.currentIndex() == 0, "all checks pass in the smoke environment"
assert dock.styles_widget is dock.settings.styles_widget
dock.settings.model_combo.setCurrentIndex(dock.settings.model_combo.findData("m"))
assert dock_module.QgsSettings().value("wxforecast/default_model") == "m"
dock_module.QgsSettings().setValue("wxforecast/default_model", "gone_model")
dock.reload_button.click()
wait(lambda: dock.catalog_task is None)
assert dock.model_combo.currentText() == "Model M", "an unknown saved model falls back"
from wxforecast_qgis import settings_tab  # noqa: E402
failing = settings_tab.SettingsTab([settings_tab.Check("zarr", False, "2.18.0", "too_old")])
assert "2.18.0" in " ".join(label.text() for label in failing.findChildren(settings_tab.QLabel))
failing.checks_widget.copy_button.click()
assert "ERROR zarr" in QgsApplication.clipboard().text()
```

- [ ] **Step 2:** `make smoke`: FAIL (`AttributeError: tabs`).
- [ ] **Step 3:** Implement `settings_tab.py` and the `dock.py` changes per Interfaces; add every new `tr` literal to `FRENCH`.
- [ ] **Step 4:** `make smoke test lint` PASS (the existing styles assertions at `smoke_test.py:368-378` must pass unchanged).
- [ ] **Step 5: Commit** `git commit -m "Add a Settings tab: styles, default model, language and requirement checks"`

### Task 4: Checks from the missing-packages message bar

**Files:**
- Modify: `qgis/wxforecast_qgis/missing.py`, `qgis/wxforecast_qgis/i18n.py` (reworded message and button)
- Test: `qgis/smoke_test.py` (end, before `app.exitQgis()`), `qgis/zip_check.py` (missing branch stays green)

**Interfaces:**
- Consumes: `checks.run_all()`, `settings_tab.ChecksWidget`.
- Produces: `MissingPackagesPlugin.initGui` pushes a message bar widget (`iface.messageBar().createMessage(TAG, message)`) with a `QPushButton(tr("Show requirements"))` attribute `button`; clicking it creates once `self.dock = QgsDockWidget(tr("Weather forecast requirements"))` holding `ChecksWidget(run_all())`, added with `iface.addDockWidget(RightDockWidgetArea, ...)`. `unload` removes and deletes the dock if created. Message wording covers missing or too old packages (existing text adapted, keeps the `{packages}` and `{url}` placeholders).

- [ ] **Step 1: Write the failing smoke assertions:**

```python
from wxforecast_qgis.missing import MissingPackagesPlugin  # noqa: E402
docks = []
iface.addDockWidget = lambda area, widget: docks.append(widget)
iface.removeDockWidget = docks.remove
standin = MissingPackagesPlugin(iface, ["zarr"], wxforecast_qgis.HELP_URL)
standin.initGui()
standin.button.click()
assert len(docks) == 1 and docks[0].findChild(settings_tab.ChecksWidget) is not None
standin.unload()
assert docks == []
```

- [ ] **Step 2:** `make smoke`: FAIL (`AttributeError: button`).
- [ ] **Step 3:** Implement per Interfaces.
- [ ] **Step 4:** `make smoke test lint` PASS; `make zip && python3 qgis/zip_check.py dist/wxforecast_qgis-*.zip installed` prints `ZIPCHECK OK`.
- [ ] **Step 5: Commit** `git commit -m "Open the requirement checks from the missing-packages message"`

### Task 5: README

**Files:**
- Modify: `qgis/README.md:4-5` ("following the QGIS language": add "or the Language setting"), `:31` ("the plugin only shows a message saying what is missing": now the message has a Show requirements button), `## Use`: one paragraph on the Settings tab (settings, the four checks, Copy report).

- [ ] **Step 1:** Edit; `grep -cP "\x{2014}" qgis/README.md` prints `0`.
- [ ] **Step 2: Commit** `git commit -m "Document the Settings tab"`
