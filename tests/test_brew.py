"""Tests for the Homebrew detector."""

from pathlib import Path

import pytest

from whichowns.managers import brew
from whichowns.models import Location, Owner


def location_of(resolved: Path) -> Location:
    """Build a location for a command that resolves to the given path."""
    # The detector only reads the resolved path, so the other fields are fillers.
    return Location("tool", Path("/bin/tool"), resolved)


def make_keg(cellar: Path, formula: str, version: str) -> Path:
    """Create a keg with an install receipt, and return its directory."""
    keg = cellar / formula / version
    keg.mkdir(parents=True)
    (keg / brew.RECEIPT).write_text("{}")
    return keg


@pytest.mark.parametrize(
    ("prefix", "formula", "version", "inside"),
    [
        pytest.param("opt/homebrew", "ripgrep", "15.1.0", "bin/rg", id="apple-silicon"),
        pytest.param("usr/local", "ripgrep", "15.1.0", "bin/rg", id="intel"),
        pytest.param(
            "home/linuxbrew/.linuxbrew", "ripgrep", "15.1.0", "bin/rg", id="linuxbrew"
        ),
        pytest.param(
            "opt/homebrew",
            "python@3.13",
            "3.13.1",
            "Frameworks/Python.framework/Versions/3.13/bin/python3.13",
            id="nested",
        ),
        pytest.param(
            "opt/homebrew", "foo", "HEAD-abc123", "bin/foo", id="head-install"
        ),
    ],
)
def test_keg_file_is_owned_by_its_formula(
    tmp_path: Path, prefix: str, formula: str, version: str, inside: str
) -> None:
    """A file inside a keg is owned by the formula named after Cellar."""
    keg = make_keg(tmp_path / prefix / "Cellar", formula, version)

    assert brew.detect(location_of(keg / inside)) == Owner("brew", formula)


def test_first_cellar_wins(tmp_path: Path) -> None:
    """A Cellar inside a keg doesn't change the owner."""
    keg = make_keg(tmp_path / "Cellar", "foo", "1.0")
    make_keg(keg / "libexec" / "Cellar", "bar", "2.0")

    resolved = keg / "libexec" / "Cellar" / "bar" / "2.0" / "bin" / "bar"
    assert brew.detect(location_of(resolved)) == Owner("brew", "foo")


@pytest.mark.parametrize(
    "resolved",
    [
        pytest.param("usr/bin/rg", id="no-cellar"),
        pytest.param("opt/homebrew/Cellar/ripgrep/15.1.0", id="keg-itself"),
        pytest.param("opt/homebrew/Caskroom/foo/1.0/foo", id="cask"),
        pytest.param("opt/MyCellar/foo/1.0/bin/foo", id="partial-name"),
        pytest.param("home/me/Cellar/notes/2024/bin/tool", id="no-receipt"),
    ],
)
def test_file_outside_a_keg_is_not_owned(tmp_path: Path, resolved: str) -> None:
    """A file that isn't inside an installed keg isn't owned by brew."""
    assert brew.detect(location_of(tmp_path / resolved)) is None
