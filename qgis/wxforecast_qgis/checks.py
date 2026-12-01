import importlib.metadata
import importlib.util
import re
from collections.abc import Callable
from pathlib import Path
from typing import NamedTuple

REQUIREMENTS = Path(__file__).parent / "requirements.txt"


class Check(NamedTuple):
    name: str
    ok: bool
    found: str
    problem: str | None


def parse_version(text: str) -> tuple[int, ...]:
    match = re.match(r"\d+(\.\d+)*", text)
    return tuple(int(part) for part in match.group().split(".")) if match else ()


def requirements(path: Path = REQUIREMENTS) -> list[tuple[str, str]]:
    found = []
    for line in path.read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            name, _, minimum = line.partition(">=")
            found.append((name.strip(), minimum.strip()))
    return found


def package_checks(
    reqs: list[tuple[str, str]],
    version_of: Callable[[str], str] = importlib.metadata.version,
    spec_of: Callable[[str], object] = importlib.util.find_spec,
) -> list[Check]:
    results = []
    for name, minimum in reqs:
        try:
            version = version_of(name)
        except importlib.metadata.PackageNotFoundError:
            if spec_of(name) is None:
                results.append(Check(name, False, "", "missing"))
            else:
                results.append(Check(name, True, "unknown version", None))
            continue
        if parse_version(version) < parse_version(minimum):
            results.append(Check(name, False, f"{version}, needs >= {minimum}", "too_old"))
        else:
            results.append(Check(name, True, version, None))
    return results


def _probe_gdal(write: Callable[[object, object], int] | None = None) -> str:
    import numpy
    from osgeo import gdal

    versions = f"osgeo {gdal.__version__}, libgdal {gdal.VersionInfo('RELEASE_NAME')}"
    write = write or (lambda band, array: band.WriteArray(array))
    try:
        dataset = gdal.GetDriverByName("MEM").Create("", 4, 4, 1, gdal.GDT_Float32)
        if write(dataset.GetRasterBand(1), numpy.zeros((4, 4), numpy.float32)) != 0:
            raise RuntimeError(gdal.GetLastErrorMsg())
    except Exception as error:
        raise RuntimeError(f"{versions}: {error}") from error
    return versions


def gdal_check(probe: Callable[[], str] | None = None) -> Check:
    try:
        return Check("GDAL", True, (probe or _probe_gdal)(), None)
    except Exception as error:
        return Check("GDAL", False, str(error), "gdal")


def run_all() -> list[Check]:
    return [*package_checks(requirements()), gdal_check()]


def report(checks: list[Check], environment: dict[str, str]) -> str:
    lines = [f"{key}: {value}" for key, value in environment.items()]
    for check in checks:
        status = "OK" if check.ok else "ERROR"
        suffix = f" ({check.problem})" if check.problem else ""
        lines.append(f"{status} {check.name}: {check.found}{suffix}")
    return "\n".join(lines)
