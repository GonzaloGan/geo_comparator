# Design Document

## Overview

Every change stays in `geo_compare.py`, which keeps its single-file layout and public API (`parse_coordinate`, `format_distance`, `main`). New files hold tests and dev tooling only. Each defect gets a failing test first, then the smallest change that makes it pass.

## Architecture

The detection order stays the same. Digit-only strings now skip the geohash branch, and pair splitting moves into its own function.

```mermaid
flowchart TD
    A[raw text] --> B[_normalize: map look-alike symbols, strip]
    B --> C{labels present?}
    C -- yes --> L[_split_labeled: one value per axis]
    C -- no --> G{_is_geohash: 4-12 base32 chars, at least one letter}
    G -- yes --> H[pygeohash.decode: cell centre]
    G -- no --> P[_split_pair: semicolon, comma, N/S then E/W, two tokens]
    L --> X[_parse_angle for each axis]
    P --> X
    X --> R["(lat, lon)"]
```

## Components and Interfaces

### `_parse_angle(part: str, is_lat: bool) -> float` (changed)

- The sign comes from `math.copysign(1.0, degrees) < 0` instead of `degrees < 0`. `float("-0")` is `-0.0`, which equals `0.0` but keeps its sign bit. The same flag drives the ambiguity check, so `-0°7'39"W` is rejected like `-40°N`. (D1)
- After the components are parsed, each one except the last must pass `float.is_integer()`. (D5)
- Hemisphere handling, range checks and existing messages don't change.

### `_split_labeled(s: str) -> dict[str, str] | None` (new, replaces the `LABELED_RE.findall` block)

```python
_LABEL_AXES = {
    "latitude": "lat", "lat": "lat",
    "longitude": "lon", "long": "lon", "lon": "lon", "lng": "lon",
}
_LABEL_RE = re.compile(
    r"\b(" + "|".join(sorted(_LABEL_AXES, key=len, reverse=True)) + r")\b\s*[:=]?\s*",
    re.IGNORECASE,
)
```

- `_LABEL_RE.finditer` finds every label. A value runs from the end of its label match to the start of the next label, or the end of the string, with whitespace and trailing `,` or `;` stripped. (D2)
- Text before the first label is ignored, as it is today.
- Returns `None` when there are no labels, so `parse_coordinate` moves on to the other formats. Otherwise returns axis → value text.
- Raises `ValueError` when an axis appears twice. (D3) `parse_coordinate` keeps the existing "needs both latitude and longitude" error for a missing axis.
- A value such as `51,04` reaches `_parse_angle` whole and is rejected there. (D3)
- `bng-support` adds `easting` and `northing` to `_LABEL_AXES`, so the table stays the one place labels are defined.

### `_is_geohash(s: str) -> bool` (new)

`GEOHASH_RE.fullmatch(s) is not None and not s.isdigit()`. (D4)

### `_split_pair(s: str) -> tuple[str, str] | None` (new, moved out of `parse_coordinate`)

Splits at the first `;`, else the first `,`, else with the existing N/S-then-E/W regex, else into exactly two whitespace tokens. Returns `None` when none of these apply, and `parse_coordinate` raises the existing `Cannot parse coordinate '...'` error with the original text. (D6)

### `main(argv: list[str] | None = None) -> int` (changed)

Both `input()` calls sit in one `try`:

- `EOFError`: print `Error: no coordinate entered` to stderr and return 1.
- `KeyboardInterrupt`: print a newline to stderr and return 130.

(D7)

### Dev tooling (new files)

| File | Content |
| --- | --- |
| `requirements.txt` | `geopy==2.5.0`, `pygeohash==3.5.1` |
| `requirements-dev.txt` | `-r requirements.txt`, `pytest==9.2.0`, `hypothesis==6.177.0` |
| `pytest.ini` | `testpaths = tests`, `pythonpath = .` |
| `tests/test_parse.py` | example tests for each parser criterion |
| `tests/test_properties.py` | the Hypothesis properties below |
| `tests/test_cli.py` | `main()` tests and one subprocess run |

pygeohash 3.6.0 is out. The pin stays on 3.5.1, the version tested here; upgrading is a separate change.

## Data Models

No new types. `parse_coordinate` still returns `tuple[float, float]`.

## Root Causes

| ID | Root cause | Fix |
| --- | --- | --- |
| D1 | `degrees < 0` is false for `-0.0`, so `-0°7'39"` loses its sign and skips the ambiguity check | `math.copysign` |
| D2 | `LABELED_RE`'s value group `[^,;]+` runs past whitespace into the next label | values end at the next label |
| D3 | the same group stops at the comma inside `51,04`; repeated labels overwrite each other in a dict | pass the whole value on; reject repeated axes |
| D4 | the geohash alphabet includes digits, so `1234` matches `GEOHASH_RE` | require a letter |
| D5 | nothing checks non-final components for decimals | `is_integer()` check |
| D6 | only `,` and whitespace are split points | split on `;` first |
| D7 | `input()` isn't guarded | catch `EOFError` and `KeyboardInterrupt` |
| D8 | the README sample wasn't produced by the tool; it's close to geopy's spherical `great_circle` (5,837.249 km), not the ellipsoidal `geodesic` the tool uses | regenerate it from the tool |

## Correctness Properties

Each property is a Hypothesis test that runs 100 generated examples by default.

### Property 1: Decimal pairs round-trip

*For any* latitude in [-90, 90], longitude in [-180, 180] and separator `", "`, `"; "` or `" "`, parsing `f"{lat}{sep}{lon}"` returns `(lat, lon)`.

**Validates: Requirements 1.1, 1.2, 1.3**

### Property 2: DMS round-trips with its sign

*For any* sign, whole degrees, whole minutes in [0, 59] and seconds in [0, 60) written to 4 decimals, inside the axis range, the signed form (`-0°7'39.0000"`) and the hemisphere form (`0°7'39.0000"W`) parse to the same value within 1e-9. Zero degrees are included.

**Validates: Requirements 2.1, 2.4, 3.1**

### Property 3: Sign and hemisphere letter are exclusive

*For any* angle written with a leading `-` and a hemisphere letter for its axis, including `-0`, parsing raises `ValueError`.

**Validates: Requirement 2.5**

### Property 4: Labeled input ignores order and punctuation

*For any* latitude and longitude, label spellings, label order, label punctuation (`:`, `=`, space) and separator (`", "`, `"; "`, `" "`), parsing returns `(lat, lon)`.

**Validates: Requirements 4.1, 4.2, 4.3**

### Property 5: Only the last component may have decimals

*For any* two- or three-component angle where a component other than the last has a non-zero fractional part, parsing raises `ValueError`.

**Validates: Requirement 3.4**

### Property 6: Digit-only strings are never geohashes

*For any* string of 4–12 digits, `parse_coordinate` raises `ValueError`.

**Validates: Requirement 5.2**

## Error Handling

Bad input always raises `ValueError` with a message that names the axis and quotes the text. `main()` prints it as `Error: ...` and returns 1. New or changed cases:

| Input | Error |
| --- | --- |
| `-0°7'39"W` | `Ambiguous longitude: both negative sign and hemisphere 'W'` (existing text, now also for `-0`) |
| `40.5°30'N` | names the axis and says only the last component may have decimals |
| `lat=1, lat=2, lon=3` | latitude is labeled more than once |
| `lat=51,04 lon=2` | `Cannot parse latitude from '51,04'` (existing text) |
| `1234` | `Cannot parse coordinate '1234'` (existing text) |
| end of input at a prompt | `Error: no coordinate entered` |

## Testing Strategy

- pytest 9.2.0 and Hypothesis 6.177.0, installed from `requirements-dev.txt` only.
- Characterization first: before any fix, write example tests for every "SHALL CONTINUE TO" criterion and confirm they pass on the current code.
- Then each defect test-first: add the regression test, watch it fail, apply the fix, watch it pass.
- CLI tests call `main([...])` with `capsys`. Prompts use `monkeypatch.setattr("builtins.input", ...)`, including stubs that raise `EOFError` and `KeyboardInterrupt`. One subprocess test runs `python geo_compare.py` end to end.
- Don't add characterization tests for uppercase strings that look like grid references (e.g. `TQ3080`). `bng-support` changes what they mean.
- Run with `.venv\Scripts\python.exe -m pytest`.
