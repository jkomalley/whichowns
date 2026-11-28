"""Detect commands installed by dpkg.

dpkg records every file a package installs in a list under its info directory,
one absolute path per line:

    /var/lib/dpkg/info/coreutils.list
    /var/lib/dpkg/info/clang-format:amd64.list
                       ──────┬───── ──┬──
                             │        └─ architecture: stripped, since
                             │           multi-arch packages add it
                             └─ package: reported as the owner

apt, aptitude, nala and `dpkg -i` all write to this same database and none of
them records which tool was used, so the manager is always reported as dpkg.
Reading the lists directly is enough; dpkg-query would add a subprocess per
lookup for the same answer.

Merged /usr: /bin, /sbin and /lib* are symlinks into /usr on current Debian and
Ubuntu, but some packages still list the old spelling. Ubuntu 24.04's
netcat-openbsd lists /bin/nc.openbsd, while the file resolves to
/usr/bin/nc.openbsd. When the top-level directory is such a symlink, the old
spelling is tried too.

Diversions aren't handled, so a diverted command may show as unmanaged or get
the wrong owner.
"""

import os
from pathlib import Path

from whichowns.models import Location, Owner

# A module constant so tests can point the detector at fake lists.
INFO_DIR = Path("/var/lib/dpkg/info")

USR = Path("/usr")


def is_merged(directory: Path) -> bool:
    """Tell whether a top-level directory is a symlink to its /usr counterpart.

    Args:
        directory: A top-level directory, such as /bin.

    Returns:
        True if it resolves to the directory of the same name inside the sibling
        usr directory.

    """
    usr_counterpart = directory.parent / "usr" / directory.name
    return directory.is_symlink() and directory.resolve() == usr_counterpart.resolve()


def old_spelling(path: Path) -> Path | None:
    """Return a /usr path as it was spelled before the merge, if that applies.

    Args:
        path: An absolute path.

    Returns:
        The path without its /usr prefix, or None if it isn't under /usr/bin,
        /usr/sbin or /usr/lib*, or that directory isn't merged on this system.

    """
    if not path.is_relative_to(USR):
        return None
    parts = path.relative_to(USR).parts
    # A bare /usr/bin names the directory itself, which no package lists as a
    # command.
    if len(parts) < 2:  # noqa: PLR2004
        return None
    top = parts[0]
    if top not in {"bin", "sbin"} and not top.startswith("lib"):
        return None
    if not is_merged(Path("/", top)):
        return None
    return Path("/", *parts)


def candidates(location: Location) -> list[str]:
    """List the paths to look for, best first.

    Args:
        location: Where the command was found.

    Returns:
        The resolved path, then the PATH match, each followed by its old
        spelling where that applies, without duplicates.

    """
    found: list[str] = []
    for path in (location.resolved, location.path):
        for candidate in (path, old_spelling(path)):
            if candidate is not None and str(candidate) not in found:
                found.append(str(candidate))
    return found


def detect(location: Location) -> Owner | None:
    """Report the package whose file list holds the command.

    Args:
        location: Where the command was found.

    Returns:
        The package that owns the command, or None if no list holds it.

    """
    rank = {name: index for index, name in enumerate(candidates(location))}
    best: tuple[int, str] | None = None
    # Sorted so the answer doesn't depend on directory order when two lists hold
    # candidates of the same rank.
    for listing in sorted(INFO_DIR.glob("*.list")):
        try:
            data = listing.read_bytes()
        except OSError:
            continue
        # os.fsdecode decodes the way Path does, so a filename that isn't valid
        # UTF-8 still compares equal. Not splitlines(): it also splits on
        # characters a filename may contain.
        lines = os.fsdecode(data).split("\n")
        index = min((rank[line] for line in lines if line in rank), default=None)
        if index is not None and (best is None or index < best[0]):
            best = (index, listing.stem.partition(":")[0])
            if index == 0:
                break
    if best is None:
        return None
    return Owner("dpkg", best[1])
