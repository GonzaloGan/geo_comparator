# Requirements Document

## Introduction

`geo_compare.py` is a single-file CLI and library. It parses two coordinates in auto-detected formats and prints the WGS-84 geodesic distance between them. It has no automated tests.

This spec does two things:

1. Records today's correct behaviour as requirements and locks it in with tests. Those criteria say "SHALL CONTINUE TO".
2. Fixes the defects below, each one test-first.

The defects were reproduced on 2026-12-16 with Python 3.14.6, geopy 2.5.0 and pygeohash 3.5.1. The Ctrl+C case in D7 follows from the code and was not run.

| ID | Input | Current result | Expected result |
| --- | --- | --- | --- |
| D1 | `51°30'26"N, -0°7'39"` | longitude `+0.1275` (sign lost) | longitude `-0.1275` |
| D1 | `51°30'26"N, -0°7'39"W` | accepted as `-0.1275` | error: sign and hemisphere both given |
| D2 | `lat=51.04 lng=-1.75` | error: needs both latitude and longitude | `(51.04, -1.75)` |
| D3 | `lat=51,04 lon=2` | `(51.0, 2.0)`, decimals silently dropped | error quoting `51,04` |
| D3 | `lat=1, lat=2, lon=3` | `(2.0, 3.0)`, first latitude silently dropped | error: latitude labeled twice |
| D4 | `1234`, `530000` | decoded as geohashes in Antarctica | error: cannot parse |
| D5 | `40.5°30'N, 2°E` | `(41.0, 2.0)` | error: only the last component may have decimals |
| D6 | `48.8566; 2.3522` | error | `(48.8566, 2.3522)` |
| D7 | end of input or Ctrl+C at a prompt | Python traceback | one-line message, exit code 1 or 130 |
| D8 | README Paris–New York example | shows `5,837.413 km` | the tool prints `5,852.935 km` |

Grid references that are also valid geohashes (e.g. `TQ3080`) are handled by the `bng-support` spec, which builds on this one.

## Glossary

- **Parser**: `parse_coordinate(text)` in `geo_compare.py`. Returns `(lat, lon)` in decimal degrees or raises `ValueError`.
- **CLI**: `main(argv)`, run as `python geo_compare.py`.
- **Angle**: the text for one axis, e.g. `40°26'46"N`.
- **Component**: one number in an angle: degrees, minutes or seconds.
- **Hemisphere letter**: `N`, `S`, `E` or `W` before or after an angle, in any case.
- **Label**: `lat`, `latitude`, `lon`, `long`, `longitude` or `lng`, in any case.
- **Geohash**: 4–12 characters from `0123456789bcdefghjkmnpqrstuvwxyz`, in any case, decoded to the centre of its cell.

## Requirements

### Requirement 1: Decimal-degree pairs

**User Story:** As a user, I want to paste a latitude/longitude pair in the usual decimal forms, so that I don't have to reformat it.

#### Acceptance Criteria

1. WHEN the input is two numbers separated by a comma, THE Parser SHALL CONTINUE TO return them as latitude and longitude (`48.8566, 2.3522`).
2. WHEN the input is two numbers separated only by whitespace, THE Parser SHALL CONTINUE TO return them as latitude and longitude (`40.7128 -74.0060`).
3. WHEN the input is two numbers separated by a semicolon, THE Parser SHALL return them as latitude and longitude (`48.8566; 2.3522`, D6).
4. WHEN unlabeled input is not a geohash, THE Parser SHALL split it at the first semicolon if there is one, else at the first comma, else after an N/S hemisphere letter (Requirement 2.2), else into exactly two whitespace-separated parts.
5. IF the latitude is outside ±90 or the longitude is outside ±180, THEN THE Parser SHALL CONTINUE TO raise `ValueError` naming the axis and the limit.
6. IF either half is not a valid angle, THEN THE Parser SHALL CONTINUE TO raise `ValueError` quoting the text it couldn't parse.
7. IF the input is empty or only whitespace, THEN THE Parser SHALL CONTINUE TO raise `ValueError`.

### Requirement 2: Signs and hemisphere letters

**User Story:** As a user, I want signs and hemisphere letters handled strictly, so that a point never lands in the wrong hemisphere without an error.

#### Acceptance Criteria

1. WHEN an angle has a hemisphere letter before or after it, THE Parser SHALL CONTINUE TO make `S` and `W` negative and `N` and `E` positive (`N40.5`, `40.5n`, `74.006W`).
2. WHEN unlabeled input has no comma or semicolon, its first angle ends in `N` or `S` and its second ends in `E` or `W`, THE Parser SHALL CONTINUE TO split it after the `N`/`S` letter (`40°26'46"N 79°58'56"W`).
3. IF a hemisphere letter belongs to the other axis, THEN THE Parser SHALL CONTINUE TO raise `ValueError` naming the letter and the axis (`79°58'56"W 40°26'46"N`).
4. WHEN the degrees are written as `-0` and minutes or seconds follow, THE Parser SHALL return a negative angle (`-0°7'39"` → `-0.1275`, D1).
5. IF an angle has both a minus sign and a hemisphere letter, THEN THE Parser SHALL raise `ValueError` reporting the ambiguity, including when the degrees are `-0` (`-40°N`, `-0°7'39"W`, D1).

### Requirement 3: Degrees, minutes and seconds

**User Story:** As a user, I want to enter angles as degrees-minutes-seconds or degrees and decimal minutes, with or without symbols, so that I can paste from maps, GPS units and documents.

#### Acceptance Criteria

1. WHEN an angle has one, two or three components, THE Parser SHALL CONTINUE TO read them as degrees, minutes and seconds, separated by `°`, `'`, `"` or spaces (`40°26'46"N`, `40°26.767'N`, `40 26 46 N`).
2. WHEN an angle uses `º`, `˚` or `⁰` for degrees, or prime or curly quotes for minutes and seconds, THE Parser SHALL CONTINUE TO read them as `°`, `'` and `"`.
3. IF minutes or seconds are negative or 60 or more, THEN THE Parser SHALL CONTINUE TO raise `ValueError`.
4. IF a component other than the last has a non-zero fractional part, THEN THE Parser SHALL raise `ValueError` saying only the last component may have decimals (`40.5°30'`, `40°26.5'30"`, D5), while `40°26.767'` and `40°26'46.5"` stay valid.
5. IF an angle has more than three components, or a component isn't a number, THEN THE Parser SHALL CONTINUE TO raise `ValueError`.

### Requirement 4: Labeled input

**User Story:** As a user, I want to paste labeled coordinates the way apps and logs print them, so that I don't have to strip the labels first.

#### Acceptance Criteria

1. WHEN the input has one latitude label and one longitude label, THE Parser SHALL CONTINUE TO read the value after each, in either order (`Latitude: 51.0407754, Longitude: -1.7588855`, `Longitude: -1.75, Latitude: 51.04`).
2. WHEN a label is followed by `:`, `=` or only whitespace, THE Parser SHALL CONTINUE TO accept it (`lat: 51, lon: 2`, `lat=51, lon=2`, `lat 51, lon 2`).
3. WHEN labeled values are separated by a comma, a semicolon or only whitespace, THE Parser SHALL read each value up to the next label (`lat=51.04 lng=-1.75`, `Latitude: 51.04 Longitude: -1.75`, D2).
4. WHEN a labeled value is an angle containing spaces, THE Parser SHALL read the whole angle (`lat 40 26 46 N lon 79 58 56 W`, D2).
5. IF only one axis is labeled, THEN THE Parser SHALL CONTINUE TO raise `ValueError` saying both are needed.
6. IF an axis is labeled more than once, THEN THE Parser SHALL raise `ValueError` naming that axis (`lat=1, lat=2, lon=3`, D3).
7. IF a labeled value is not a valid angle, THEN THE Parser SHALL raise `ValueError` quoting the whole value rather than reading part of it (`lat=51,04 lon=2`, D3).

### Requirement 5: Geohashes

**User Story:** As a user, I want to enter geohashes, so that I can compare encoded locations.

#### Acceptance Criteria

1. WHEN the input is 4–12 geohash characters including at least one letter, THE Parser SHALL CONTINUE TO decode it, in any case, to the centre of its cell (`u09tvw0f` → `48.856630, 2.352276`).
2. IF the input is only digits, THEN THE Parser SHALL raise `ValueError` instead of decoding it as a geohash (`1234`, `530000`, D4).

### Requirement 6: Distance output

**User Story:** As a user, I want the distance in common units, so that I can use whichever I need.

#### Acceptance Criteria

1. WHEN both coordinates parse, THE CLI SHALL CONTINUE TO print each point's latitude and longitude to 6 decimals, then the WGS-84 geodesic distance in km (3 decimals), m (1 decimal), mi (3 decimals) and nmi (3 decimals), with thousands separators.
2. WHEN run as `python geo_compare.py "48.8566, 2.3522" "40.7128, -74.0060"`, THE CLI SHALL CONTINUE TO print `5,852.935 km`, `5,852,935.3 m`, `3,636.845 mi` and `3,160.332 nmi`.

### Requirement 7: Command-line behaviour

**User Story:** As a user, I want predictable prompts, messages and exit codes, so that I can use the tool by hand and in scripts.

#### Acceptance Criteria

1. WHEN both coordinates are given as arguments, THE CLI SHALL CONTINUE TO use them without prompting.
2. WHEN a coordinate argument is missing, THE CLI SHALL CONTINUE TO prompt for it on stdin.
3. IF a coordinate can't be parsed, THEN THE CLI SHALL CONTINUE TO print `Error: <message>` to stderr and exit with code 1.
4. IF stdin ends while the CLI is prompting, THEN THE CLI SHALL print `Error: no coordinate entered` to stderr and exit with code 1, without a traceback (D7).
5. IF the user presses Ctrl+C while the CLI is prompting, THEN THE CLI SHALL exit with code 130 without a traceback (D7).
6. IF the command-line arguments are invalid, THEN THE CLI SHALL CONTINUE TO print argparse's usage message and exit with code 2.

### Requirement 8: Library use

**User Story:** As a developer, I want to call the parser from Python, so that I can reuse it in my own scripts.

#### Acceptance Criteria

1. THE Parser SHALL CONTINUE TO be importable with `from geo_compare import parse_coordinate`, take one string and return a `(lat, lon)` tuple of floats.
2. IF the input can't be parsed, THEN THE Parser SHALL CONTINUE TO raise `ValueError` and no other exception type.

### Requirement 9: Tests and pinned dependencies

**User Story:** As a maintainer, I want automated tests and pinned dependencies, so that fixes stay fixed and installs are repeatable.

#### Acceptance Criteria

1. THE project SHALL have a pytest suite under `tests/` that runs with `python -m pytest` from the project root.
2. THE test suite SHALL cover every acceptance criterion in Requirements 1–8, with a regression test for each defect D1–D7 that fails on the code before its fix.
3. THE project SHALL pin runtime dependencies in `requirements.txt` to the tested versions: `geopy==2.5.0` and `pygeohash==3.5.1`.
4. THE project SHALL list test dependencies with exact versions in `requirements-dev.txt` (`pytest==9.2.0`, `hypothesis==6.177.0`), and that file SHALL include `requirements.txt`.

### Requirement 10: Documentation

**User Story:** As a user, I want the README to match what the tool does, so that I can trust its examples.

#### Acceptance Criteria

1. THE README SHALL show example output that the tool actually prints for the documented command (D8).
2. THE README SHALL list exit codes 0, 1, 2 and 130.
3. THE README SHALL document the semicolon separator, whitespace-separated labeled values, the rule that only the last component may have decimals, and the rule that geohashes need at least one letter.
4. THE README SHALL explain how to install the test dependencies and run the tests.

## Out of Scope

- Decimal commas (`48,8566; 2,3522`), common in many European locales. They stay an error and could be a follow-up.
- Swapping longitude/latitude order automatically.
- Changes to the output format.
- British National Grid input (see `bng-support`).
