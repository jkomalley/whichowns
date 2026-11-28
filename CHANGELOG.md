# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- dpkg detection: a command installed from a Debian package, by apt or any other tool, is reported as `<package> (dpkg)`. Diverted commands aren't handled. ([#12](https://github.com/jkomalley/whichowns/issues/12))

## [0.1.0] - 2026-11-28

### Added

- Homebrew detection: a command installed by a formula is reported as `<formula> (brew)`, on macOS and Linux. Casks aren't detected. ([#10](https://github.com/jkomalley/whichowns/issues/10), [#39](https://github.com/jkomalley/whichowns/pull/39))

## [0.0.1] - 2026-11-06

### Added

- `whichowns` command, which reports every command it finds as unmanaged until package manager detectors are added.

[Unreleased]: https://github.com/jkomalley/whichowns/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/jkomalley/whichowns/compare/v0.0.1...v0.1.0
[0.0.1]: https://github.com/jkomalley/whichowns/releases/tag/v0.0.1
