# Requirements Document

## Introduction

Add British National Grid (BNG) input to `geo_compare.py`. Users can enter Ordnance Survey grid references (`TQ 30 80`, `TG5140913177`) or labeled eastings and northings in metres (`Easting: 530500, Northing: 180500`), and mix them with every existing format. BNG positions are on the OSGB36 datum (EPSG:27700). The tool converts them to WGS-84 with Ordnance Survey's OSTN15 transformation, through the `convertbng` package, then measures the geodesic distance as it does today.

This spec depends on `core-parser-hardening`, which adds the test suite and the label-table parser extended here.

Decisions already made:

- Conversion uses `convertbng` (OSTN15).
- Letter case separates grid references from geohashes: uppercase is BNG, lowercase is geohash.

Checked on 2026-12-16 with Python 3.14.6 on Windows x64: `convertbng` 2.0.0 installs from a wheel, pulls in NumPy 2.5.5, and reproduces OS test point TP01 to better than 1×10⁻⁸ degrees.

## Glossary

- **BNG**: the Ordnance Survey National Grid on the OSGB36 datum (EPSG:27700).
- **Grid reference**: two letters naming a 100 km square, then 2, 4, 6, 8 or 10 digits split evenly between easting and northing.
- **Easting, northing**: metres east and north of the grid's false origin, south-west of the Isles of Scilly.
- **Precision**: the size of the square a grid reference names: 10 km for 2 digits, 1 km for 4, 100 m for 6, 10 m for 8, 1 m for 10.
- **OSTN15**: Ordnance Survey's official transformation between ETRS89 and OSGB36. Positions outside its coverage have no transformation.
- **ETRS89**: the European reference frame OSTN15 works in. OS treats it as equivalent to WGS-84 for mapping; the two differ by under a metre.
- **BNG-shaped**: text whose first character is `H`, `J`, `N`, `O`, `S` or `T`, whose second is a letter, and whose remainder is digits and whitespace with at least one digit, in any letter case.
- **Parser**, **CLI**: as defined in `core-parser-hardening`.

## Requirements

### Requirement 1: Grid references

**User Story:** As a UK user, I want to enter grid references as maps and documents print them, so that I can compare them with other coordinates.

#### Acceptance Criteria

1. WHEN the input is two uppercase letters naming a 100 km square followed by 2, 4, 6, 8 or 10 digits, THE Parser SHALL read it as a grid reference (`TQ3080`, `NN 166 712`, `TG5140913177`).
2. WHEN the digits form one block, THE Parser SHALL use the first half as the easting and the second half as the northing.
3. WHEN the digits form two whitespace-separated groups of equal length, THE Parser SHALL use the first group as the easting and the second as the northing (`TQ 30 80`, `TQ 30000 80000`).
4. THE Parser SHALL resolve a grid reference to the centre of the square it names (`TQ 30 80` → E 530500, N 180500; `TG 51409 13177` → E 651409.5, N 313177.5).
5. THE Parser SHALL accept a square only if its first letter is `H`, `J`, `N`, `O`, `S` or `T`, its second letter is any letter except `I`, and it lies within the grid's extent of 0–700 km east and 0–1300 km north.
6. IF a single digit block has an odd length, or there are more than 10 digits, THEN THE Parser SHALL raise `ValueError` stating the digit rule (`TQ308`).
7. IF the two digit groups differ in length, or there are more than two groups, THEN THE Parser SHALL raise `ValueError` (`TQ 30 800`, `TQ 3 0 8 0`).
8. IF the letters name a square outside the grid or use `I`, THEN THE Parser SHALL raise `ValueError` naming the square (`TE 12 34`, `SI 12 34`).

### Requirement 2: Labeled eastings and northings

**User Story:** As a GIS user, I want to enter numeric eastings and northings, so that I can use values from datasets that don't carry grid letters.

#### Acceptance Criteria

1. WHEN the input labels one value `easting` (or `eastings`) and one `northing` (or `northings`), in any case, THE Parser SHALL read them as BNG metres, following the same punctuation, separator and ordering rules as labeled latitude and longitude (`Easting: 530500, Northing: 180500`, `northing=180500 easting=530500`).
2. WHEN an easting or northing has decimals, THE Parser SHALL keep them (`Easting: 651409.903, Northing: 313177.27`).
3. IF the easting or the northing is missing, or either is labeled twice, THEN THE Parser SHALL raise `ValueError`.
4. IF the input mixes latitude/longitude labels with easting/northing labels, THEN THE Parser SHALL raise `ValueError`.
5. IF the easting is outside 0–700000 or the northing is outside 0–1300000, THEN THE Parser SHALL raise `ValueError` naming the axis and the range.
6. IF a value is not a plain number, THEN THE Parser SHALL raise `ValueError` quoting it (`Easting: 530,500, Northing: 180500`).

### Requirement 3: Telling grid references from geohashes

**User Story:** As a user who enters both grid references and geohashes, I want one simple rule for text that could be either, so that `TQ3080` never silently lands in Iran.

#### Acceptance Criteria

1. WHEN a BNG-shaped input has both letters in uppercase, THE Parser SHALL treat it as a grid reference even if it is also a valid geohash (`TQ3080` → about 51.508, -0.121, not 35.247, 57.662).
2. IF a BNG-shaped input with both letters in uppercase is not a valid grid reference or is outside OSTN15 coverage, THEN THE Parser SHALL raise `ValueError` explaining why and SHALL NOT fall back to decoding it as a geohash; WHEN its lowercase form is a valid geohash, the message SHALL say to write geohashes in lowercase (`TQ308`).
3. WHEN a BNG-shaped input does not have both letters in uppercase and is a valid geohash, THE Parser SHALL CONTINUE TO decode it as a geohash (`tq3080`, `Tq3080`).
4. WHEN a BNG-shaped input does not have both letters in uppercase and is not a valid geohash, THE Parser SHALL read it as a grid reference (`tq 30 80`, `so3080`).
5. WHEN the CLI decodes a BNG-shaped input as a geohash and that input in uppercase is a valid grid reference, THE CLI SHALL print a one-line note to stderr suggesting the uppercase form, and its stdout and exit code SHALL be the same as without the note.
6. WHEN an input is not BNG-shaped, THE Parser SHALL CONTINUE TO handle it as before this feature (`u09tvw0f`, `U09TVW0F`, `40°26'46"N 79°58'56"W`).

### Requirement 4: Conversion to WGS-84

**User Story:** As a user, I want BNG positions converted with Ordnance Survey's official transformation, so that distances are accurate to well under a metre.

#### Acceptance Criteria

1. WHEN the Parser reads a BNG position, THE Parser SHALL convert its easting and northing from OSGB36 to WGS-84 latitude and longitude with OSTN15, using `convertbng.cutil.convert_lonlat` and treating ETRS89 as WGS-84.
2. THE conversion SHALL match the ETRS89 latitude and longitude of Ordnance Survey's OSTN15 test points within 1×10⁻⁶ degrees (about 0.1 m) for TP01 (Isles of Scilly), TP09 (London), TP22 (Flamborough Head), TP31 (St Kilda) and TP40 (Foula, Shetland).
3. IF a position is outside OSTN15 coverage, THEN THE Parser SHALL raise `ValueError` saying so (`HP 00 90`, north of the 1250 km limit).
4. THE Parser SHALL return BNG positions as a `(lat, lon)` tuple of floats, like every other format.

### Requirement 5: Mixed inputs and output

**User Story:** As a user, I want to compare a BNG position with any other format, so that I can mix data sources.

#### Acceptance Criteria

1. WHEN either or both coordinates are BNG, THE CLI SHALL print the same output as for other formats: each point's WGS-84 latitude and longitude, then the WGS-84 geodesic distance.
2. WHEN both coordinates are BNG, THE CLI SHALL measure the WGS-84 geodesic distance, not the straight-line distance on the grid (`TQ 30 80` to `TQ 31 80` is 1,000.18 m, against 1,000 m on the grid).

### Requirement 6: Dependency and documentation

**User Story:** As a maintainer, I want the new dependency pinned and documented, so that installs keep working.

#### Acceptance Criteria

1. THE project SHALL add `convertbng==2.0.0` to `requirements.txt`.
2. THE README SHALL state Python 3.11+ (the `convertbng` minimum) and mention that `convertbng` installs NumPy.
3. THE README SHALL document both BNG input forms, the centre-of-square rule, the uppercase/lowercase rule, the OSTN15 coverage limit and the accuracy, including that ETRS89 is treated as WGS-84.
4. THE Parser SHALL CONTINUE TO pass the full `core-parser-hardening` test suite.

## Out of Scope

- BNG output (printing results as grid references or eastings/northings).
- Unlabeled numeric pairs as eastings/northings. `530500, 180500` stays a latitude/longitude pair and fails the range check.
- Single-letter labels such as `E=` and `N=`, which clash with hemisphere letters.
- Irish Grid, Irish Transverse Mercator, Channel Islands grids, UTM and MGRS.
- Grid (planar) distances and heights (OSGM15).
- Letters-only squares (`TQ`) and quadrant or tetrad suffixes (`TQ38NW`, `TQ38A`).
- Prefixes such as `bng:` or `geohash:`.
