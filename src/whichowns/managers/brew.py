"""Detect commands installed by Homebrew.

Homebrew installs each formula into its own keg and links the commands into
the prefix's bin directory:

    <prefix>/bin/rg ──symlink──▶ <prefix>/Cellar/ripgrep/15.1.0/bin/rg

    prefix: /opt/homebrew (Apple Silicon), /usr/local (Intel),
            /home/linuxbrew/.linuxbrew (Linux)

locate() has already followed every symlink, so the resolved path points into
the keg, and the path alone names the owner. Running brew isn't needed, and
would cost a second or more per lookup.

How a resolved path is read:

    /opt/homebrew/Cellar/ripgrep/15.1.0/bin/rg
                  ──┬─── ───┬─── ──┬─── ─┬────
                    │       │      │     └─ at least one part: the file
                    │       │      └─ version: any name, since HEAD installs
                    │       │         use names like "HEAD-abc123"
                    │       └─ formula: reported as the package
                    └─ first "Cellar" part: a keg can hold its own Cellar
                       deeper down, but the outermost one is Homebrew's

    keg = .../Cellar/<formula>/<version>/
          must hold INSTALL_RECEIPT.json, which Homebrew writes into every keg
          it installs. This stops an unrelated directory named Cellar from
          matching, without tying detection to a list of known prefixes.

Casks live under Caskroom and aren't detected. A command copied out of a keg,
rather than linked, no longer resolves into the Cellar and isn't detected
either.
"""

from pathlib import Path

from whichowns.models import Location, Owner

# Homebrew writes this into every keg it installs. Requiring it stops an
# unrelated directory that happens to be named Cellar from matching.
RECEIPT = "INSTALL_RECEIPT.json"


def detect(location: Location) -> Owner | None:
    """Report the formula whose keg holds the command's resolved file.

    Args:
        location: Where the command was found.

    Returns:
        The formula that owns the command, or None if the file isn't in a keg.

    """
    parts = location.resolved.parts
    if "Cellar" not in parts:
        return None
    index = parts.index("Cellar")
    # A keg file needs a formula, a version and a name after Cellar. The version's
    # format isn't checked because HEAD installs use names like "HEAD-abc123".
    if len(parts) < index + 4:
        return None
    keg = Path(*parts[: index + 3])
    if not (keg / RECEIPT).is_file():
        return None
    return Owner("brew", parts[index + 1])
