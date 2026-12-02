import importlib.metadata
import importlib.util
from pathlib import Path

import pytest

PLUGIN = Path(__file__).parents[1] / "qgis" / "wxforecast_qgis"
spec = importlib.util.spec_from_file_location("checks", PLUGIN / "checks.py")
checks = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checks)


def test_parse_version():
    assert checks.parse_version("3.1.2") == (3, 1, 2)
    assert checks.parse_version("3.1.0rc1") == (3, 1, 0)
    assert checks.parse_version("3.8.0+local") == (3, 8, 0)
    assert checks.parse_version("1.10") > checks.parse_version("1.9")


def test_requirements(tmp_path):
    path = tmp_path / "requirements.txt"
    path.write_text("icechunk>=2.3\n# comment\n\nzarr >= 3.1\nsomepkg\n")
    assert checks.requirements(path) == [("icechunk", "2.3"), ("zarr", "3.1"), ("somepkg", "")]
    assert [name for name, _ in checks.requirements()] == ["icechunk", "zarr", "pmtiles"]


def test_package_checks():
    versions = {"icechunk": "2.4.0", "zarr": "2.18.0"}

    def version_of(name):
        if name not in versions:
            raise importlib.metadata.PackageNotFoundError(name)
        return versions[name]

    reqs = [("icechunk", "2.3"), ("zarr", "3.1"), ("pmtiles", "3.8"), ("vendored", "1.0")]
    spec_of = lambda name: object() if name == "vendored" else None  # noqa: E731
    assert checks.package_checks(reqs, version_of, spec_of) == [
        checks.Check("icechunk", True, "2.4.0", None),
        checks.Check("zarr", False, "2.18.0, needs >= 3.1", "too_old"),
        checks.Check("pmtiles", False, "", "missing"),
        checks.Check("vendored", True, "unknown version", None),
    ]


def test_gdal_check():
    assert checks.gdal_check(lambda: "osgeo 3.12.2, libgdal 3.12.2") == checks.Check(
        "GDAL", True, "osgeo 3.12.2, libgdal 3.12.2", None
    )

    def broken():
        raise RuntimeError("Unhandled version of GDALRasterIOExtraArg")

    failed = checks.gdal_check(broken)
    assert not failed.ok and failed.problem == "gdal" and "GDALRasterIOExtraArg" in failed.found

    def no_osgeo():
        raise ImportError("No module named 'osgeo'")

    assert checks.gdal_check(no_osgeo).problem == "gdal"


def test_probe_gdal_fails_on_nonzero_write():
    pytest.importorskip("osgeo")
    assert checks._probe_gdal(lambda band, array: 0).startswith("osgeo")
    with pytest.raises(RuntimeError, match="osgeo"):
        checks._probe_gdal(lambda band, array: 3)


def test_report():
    text = checks.report(
        [checks.Check("zarr", False, "2.18.0", "too_old"), checks.Check("GDAL", True, "osgeo 3.12.2", None)],
        {"QGIS": "4.2.3"},
    )
    assert "QGIS: 4.2.3" in text
    assert "ERROR zarr: 2.18.0 (too_old)" in text
    assert "OK GDAL: osgeo 3.12.2" in text
