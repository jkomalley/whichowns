"""Tests for the dpkg detector."""

from pathlib import Path

import pytest

from whichowns.managers import dpkg
from whichowns.models import Location, Owner

# Kept before the autouse fixture replaces it, so its own tests run the real one.
real_is_merged = dpkg.is_merged


@pytest.fixture(autouse=True)
def info_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Point the detector at an empty info directory on an unmerged system."""
    info = tmp_path / "info"
    info.mkdir()
    monkeypatch.setattr(dpkg, "INFO_DIR", info)
    # The host's own /bin must not decide the result.
    monkeypatch.setattr(dpkg, "is_merged", lambda _: False)
    return info


@pytest.fixture
def merged(monkeypatch: pytest.MonkeyPatch) -> None:
    """Treat every top-level directory as a symlink into /usr."""
    monkeypatch.setattr(dpkg, "is_merged", lambda _: True)


def write_list(info: Path, name: str, *paths: str) -> None:
    """Write a package's file list, with the directories dpkg also records."""
    (info / name).write_text("\n".join(["/.", "/usr", "/usr/bin", *paths]) + "\n")


def location(path: str, resolved: str | None = None) -> Location:
    """Build a location for a command that may resolve elsewhere."""
    return Location("tool", Path(path), Path(resolved or path))


def test_listed_file_is_owned_by_its_package(info_dir: Path) -> None:
    """A file in a package's list is owned by that package."""
    write_list(info_dir, "coreutils.list", "/usr/bin/ls")

    assert dpkg.detect(location("/usr/bin/ls")) == Owner("dpkg", "coreutils")


def test_architecture_is_stripped(info_dir: Path) -> None:
    """A multi-arch list name reports the package without its architecture."""
    write_list(info_dir, "clang-format:amd64.list", "/usr/bin/clang-format")

    owner = dpkg.detect(location("/usr/bin/clang-format"))

    assert owner == Owner("dpkg", "clang-format")


def test_resolved_path_wins_over_path(info_dir: Path) -> None:
    """The package listing the resolved file wins over one listing the symlink."""
    # Named so the symlink's list is read first.
    write_list(info_dir, "a-python3.list", "/usr/bin/python3")
    write_list(info_dir, "b-python3.13.list", "/usr/bin/python3.13")

    owner = dpkg.detect(location("/usr/bin/python3", "/usr/bin/python3.13"))

    assert owner == Owner("dpkg", "b-python3.13")


def test_path_is_used_when_resolved_is_not_listed(info_dir: Path) -> None:
    """The symlink's package is reported when no list holds the resolved file."""
    write_list(info_dir, "tool.list", "/usr/bin/tool")

    owner = dpkg.detect(location("/usr/bin/tool", "/opt/tool/bin/tool"))

    assert owner == Owner("dpkg", "tool")


def test_first_list_wins_a_tie(info_dir: Path) -> None:
    """When two lists hold the same file, the first by name is reported."""
    write_list(info_dir, "a.list", "/usr/bin/tool")
    write_list(info_dir, "b.list", "/usr/bin/tool")

    assert dpkg.detect(location("/usr/bin/tool")) == Owner("dpkg", "a")


@pytest.mark.usefixtures("merged")
def test_old_spelling_matches_on_merged_usr(info_dir: Path) -> None:
    """A file listed under /bin matches its /usr/bin path on a merged system."""
    write_list(info_dir, "netcat-openbsd.list", "/bin/nc.openbsd")

    owner = dpkg.detect(location("/usr/bin/nc", "/usr/bin/nc.openbsd"))

    assert owner == Owner("dpkg", "netcat-openbsd")


def test_old_spelling_is_ignored_without_merged_usr(info_dir: Path) -> None:
    """A file listed under /bin doesn't match /usr/bin when /bin is separate."""
    write_list(info_dir, "netcat-openbsd.list", "/bin/nc.openbsd")

    assert dpkg.detect(location("/usr/bin/nc.openbsd")) is None


@pytest.mark.usefixtures("merged")
@pytest.mark.parametrize(
    ("path", "expected"),
    [
        pytest.param("/usr/bin/nc", "/bin/nc", id="bin"),
        pytest.param("/usr/sbin/ip", "/sbin/ip", id="sbin"),
        pytest.param("/usr/lib/foo/tool", "/lib/foo/tool", id="lib"),
        pytest.param("/usr/lib64/tool", "/lib64/tool", id="lib64"),
        pytest.param("/usr/share/tool", None, id="share"),
        pytest.param("/usr/bin", None, id="directory-itself"),
        pytest.param("/usr", None, id="usr-itself"),
        pytest.param("/opt/bin/tool", None, id="outside-usr"),
    ],
)
def test_old_spelling(path: str, expected: str | None) -> None:
    """Only paths under /usr/bin, /usr/sbin and /usr/lib* have an old spelling."""
    result = dpkg.old_spelling(Path(path))

    assert result == (None if expected is None else Path(expected))


def test_unlisted_file_is_not_owned(info_dir: Path) -> None:
    """A file that no list holds isn't owned by dpkg."""
    write_list(info_dir, "coreutils.list", "/usr/bin/ls")

    assert dpkg.detect(location("/usr/local/bin/tool")) is None


def test_missing_info_directory_is_not_an_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A system without dpkg owns nothing."""
    monkeypatch.setattr(dpkg, "INFO_DIR", tmp_path / "missing")

    assert dpkg.detect(location("/usr/bin/ls")) is None


def test_unreadable_list_is_skipped(info_dir: Path) -> None:
    """A list that can't be read counts as no match."""
    # A directory fails to read even as root, unlike a file with no permissions.
    (info_dir / "broken.list").mkdir()
    write_list(info_dir, "coreutils.list", "/usr/bin/ls")

    assert dpkg.detect(location("/usr/bin/ls")) == Owner("dpkg", "coreutils")


def test_non_utf8_filename_matches(info_dir: Path) -> None:
    """A listed filename that isn't valid UTF-8 matches the same path."""
    raw = b"/usr/bin/caf\xe9"
    (info_dir / "odd.list").write_bytes(raw + b"\n")

    path = Path(raw.decode(errors="surrogateescape"))

    assert dpkg.detect(location(str(path))) == Owner("dpkg", "odd")


def test_is_merged_symlink(tmp_path: Path) -> None:
    """A top-level directory linked to its /usr counterpart is merged."""
    (tmp_path / "usr" / "bin").mkdir(parents=True)
    (tmp_path / "bin").symlink_to("usr/bin")

    assert real_is_merged(tmp_path / "bin")


def test_is_merged_real_directory(tmp_path: Path) -> None:
    """A real top-level directory isn't merged."""
    (tmp_path / "usr" / "bin").mkdir(parents=True)
    (tmp_path / "bin").mkdir()

    assert not real_is_merged(tmp_path / "bin")


def test_is_merged_symlink_elsewhere(tmp_path: Path) -> None:
    """A top-level symlink that points somewhere other than /usr isn't merged."""
    (tmp_path / "usr" / "bin").mkdir(parents=True)
    (tmp_path / "other").mkdir()
    (tmp_path / "bin").symlink_to("other")

    assert not real_is_merged(tmp_path / "bin")
