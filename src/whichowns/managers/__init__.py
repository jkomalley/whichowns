"""Detector order and owner lookup."""

from collections.abc import Iterable

from whichowns.managers import brew, dpkg
from whichowns.models import Detector, Location, Owner

# dpkg goes last: it reads every package's file list, so it's the slowest, and
# the other managers install into paths dpkg doesn't list.
DETECTORS: tuple[Detector, ...] = (brew.detect, dpkg.detect)


def find_owner(
    location: Location, detectors: Iterable[Detector] = DETECTORS
) -> Owner | None:
    """Ask each detector in turn which package manager owns a command.

    Args:
        location: Where the command was found.
        detectors: Detectors to try, in order.

    Returns:
        The first owner a detector reports, or None if none match.

    """
    for detect in detectors:
        owner = detect(location)
        if owner is not None:
            return owner
    return None
