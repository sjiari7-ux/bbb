# WARERA INTELLIGENCE — Update 08 Report

## Alliance Intelligence

### Implemented
- Expanded alliance analysis with active and suspended member-country counts.
- Added member-country names when the matching country snapshot is present.
- Added leader ID and reported current/core/average development values.
- Added separate rankings for reported population, weekly damages and development.
- Added reported total damages and weekly damages per citizen to each alliance detail.
- Extended daily SQLite alliance snapshots to retain ranking values needed for historical comparisons.
- Loaded per-alliance history in the existing collection pipeline and exposed observed deltas in `data.json -> analytics -> alliances`.
- Expanded the Intelligence Assistant panel with alliance rankings, membership composition and daily comparison tables.

### Data integrity
- Uses only alliance and country fields already present in `data.json`.
- No new endpoint, scraper, or network request was introduced.
- Missing values remain `null` / unavailable; no missing value is treated as zero.
- Historical deltas are shown only when a prior daily snapshot exists. The first run after this update may not yet have a comparable baseline; a later UTC-day snapshot is needed.
- No overall alliance power score or forecast is invented.

### Verification
- Automated unit tests cover member composition, country-name resolution, historical deltas, absent history and invalid input.
- See test output generated with this release.
