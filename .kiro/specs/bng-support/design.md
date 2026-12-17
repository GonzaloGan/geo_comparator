# Design Document

## Overview

BNG support is a new input branch in `parse_coordinate`. It produces an OSGB36 easting and northing, converts them to WGS-84 with `convertbng`, and returns `(lat, lon)` like every other branch. The distance code and output don't change, and all code stays in `geo_compare.py`.

## Architecture

```mermaid
flowchart TD
    A[raw text] --> B[_normalize]
    B --> C{labels present?}
    C -- latitude/longitude --> AN[_parse_angle for each axis]
    C -- easting/northing --> EN[float and range check]
    C -- none --> U{BNG-shaped, both letters uppercase?}
    U -- yes --> GR[_parse_grid_ref, errors propagate]
    U -- no --> G{_is_geohash?}
    G -- yes --> H[pygeohash.decode]
    G -- no --> L{BNG-shaped, any case?}
    L -- yes --> GR
    L -- no --> P[_split_pair] --> AN
    GR --> CV[_osgb36_to_wgs84]
    EN --> CV
    CV --> R["(lat, lon)"]
    AN --> R
    H --> R
```

The uppercase check runs before the geohash check, which is what makes `TQ3080` a grid reference. The second BNG check, after the geohash check, picks up lowercase references that can't be geohashes, such as `tq 30 80` (space) or `so3080` (`o` isn't in the geohash alphabet).

## Components and Interfaces

### `_is_bng_shaped(s: str) -> bool`

`_GRID_REF_RE.fullmatch(s) is not None`, with `_GRID_REF_RE = re.compile(r"[HJNOSThjnost][A-Za-z][0-9\s]*[0-9][0-9\s]*")`. The classes are spelled out in ASCII rather than using `re.IGNORECASE`, which would also accept look-alikes such as the Kelvin sign `K`. The uppercase test is `s[:2].isupper()`.

### `_square_origin(letters: str) -> tuple[int, int]`

Returns the south-west corner of a 100 km square in metres. Grid letters skip `I`, leaving 25 letters per 5×5 block:

```python
_GRID_LETTERS = "ABCDEFGHJKLMNOPQRSTUVWXYZ"

first = _GRID_LETTERS.find(letters[0].upper())   # 500 km square
second = _GRID_LETTERS.find(letters[1].upper())  # 100 km square inside it
e100 = ((first - 2) % 5) * 5 + second % 5
n100 = (19 - (first // 5) * 5) - second // 5
return e100 * 100_000, n100 * 100_000
```

Examples: `SV` → (0, 0), `TQ` → (500000, 100000), `NN` → (200000, 700000), `HP` → (400000, 1200000). It raises when the first letter isn't `H`, `J`, `N`, `O`, `S` or `T`, when either letter is `I`, or when the square falls outside 0 ≤ `e100` ≤ 6 and 0 ≤ `n100` ≤ 12. That leaves 91 valid squares.

### `_parse_grid_ref(s: str) -> tuple[float, float]`

1. Separate the two letters from the digits. The digits are one block or two whitespace-separated groups.
2. One block must have an even length and is split in half. Two groups must be the same length. Anything else raises.
3. With `k` digits per axis (1–5), the square size is `size = 10 ** (5 - k)` metres.
4. Return `(e0 + int(e_digits) * size + size / 2, n0 + int(n_digits) * size + size / 2)`, the centre of the square.

When the uppercase branch fails, for a bad reference or a coverage error, and the lowercase form is a valid geohash, the message adds "For a geohash, write it in lowercase."

### `_osgb36_to_wgs84(easting: float, northing: float) -> tuple[float, float]`

```python
from convertbng.cutil import convert_lonlat

lons, lats = convert_lonlat([easting], [northing])  # longitude first
lat, lon = float(lats[0]), float(lons[0])
if math.isnan(lat) or math.isnan(lon):
    raise ValueError(f"E {easting:.0f}, N {northing:.0f} is outside OSTN15 coverage")
return lat, lon
```

- `convert_lonlat` returns NumPy float64 arrays, longitude first. Converting to `float` keeps NumPy types out of the return value.
- Coverage comes from OSTN15 through NaN, with no hand-written boundary. Measured with convertbng 2.0.0: (400500, 1290500), (450000, 1250001), (0, 0) and (-1, 100) return NaN; (500, 500), (700000, 100000) and TP01 convert. Some grid corners fall just outside because of the roughly 100 m datum shift.
- convertbng 2.0.0 ships only `convertbng.cutil`; the old `convertbng.util` module is gone.
- Import at module level. A warm import took 35 ms here.

### Labeled eastings and northings (extends `_split_labeled`)

`_LABEL_AXES` gains `eastings`/`easting` → `e` and `northings`/`northing` → `n`. `parse_coordinate` then checks the returned keys:

| Keys | Result |
| --- | --- |
| `{lat, lon}` | angles, as today |
| `{e, n}` | `float()`, range check (0–700000, 0–1300000), `_osgb36_to_wgs84` |
| latitude/longitude and easting/northing keys mixed | `ValueError`: mixes the two kinds |
| anything else | `ValueError`: needs both values of the kind present |

### CLI note in `main()`

After both arguments parse, `_grid_ref_suggestion` checks each one. If an argument is BNG-shaped, its letters aren't both uppercase, it was decoded as a geohash, and it also parses and converts as a grid reference (so the suggestion works), print to stderr:

`Note: 'tq3080' was read as a geohash. For a grid reference, write 'TQ3080'.`

`parse_coordinate` itself never prints.

### Dependencies

`requirements.txt` gains `convertbng==2.0.0`. NumPy isn't pinned: convertbng needs `numpy>=2.0.0`, and pinning NumPy 2.5.5 (Python 3.12+) would raise the minimum Python above convertbng's 3.11. Only Python 3.14.6 was tested.

## Data Models

No new public types. Eastings and northings are floats in metres inside the module.

## Correctness Properties

### Property 1: Grid references round-trip

*For any* easting in [0, 700000), northing in [0, 1300000) and k from 1 to 5 digits per axis, encoding the position as a grid reference with the test oracle below, in one-block and two-group form, and parsing it with `_parse_grid_ref` returns the centre of the 10^(5−k) m square that contains it.

**Validates: Requirements 1.1, 1.2, 1.3, 1.4, 1.5**

The oracle reads letters off a picture of the grid, independent of the parser's arithmetic:

```python
_500KM = ["HJ", "NO", "ST"]                             # rows, north to south
_100KM = ["ABCDE", "FGHJK", "LMNOP", "QRSTU", "VWXYZ"]  # rows, north to south

def square_letters(e100: int, n100: int) -> str:
    return _500KM[2 - n100 // 5][e100 // 5] + _100KM[4 - n100 % 5][e100 % 5]
```

### Property 2: Uppercase grid-reference-shaped text never becomes a geohash

*For any* BNG-shaped string with both letters uppercase, `parse_coordinate` returns `_osgb36_to_wgs84(*_parse_grid_ref(s))` when that succeeds, and raises `ValueError` otherwise.

**Validates: Requirements 3.1, 3.2**

### Property 3: Lowercase geohashes are unchanged

*For any* lowercase geohash with at least one letter, `parse_coordinate` returns `pygeohash.decode` of it.

**Validates: Requirements 3.3, 3.6**

### Property 4: Labeled eastings and northings ignore order and punctuation

*For any* easting and northing inside OSTN15 coverage, label spelling, order, punctuation and separator, parsing returns `_osgb36_to_wgs84(e, n)`. Generated points outside coverage are discarded with `assume`.

**Validates: Requirement 2.1**

## Error Handling

All errors are `ValueError`, printed by `main()` as `Error: ...` with exit code 1.

| Input | Error |
| --- | --- |
| `TQ308` | needs an even number of digits (2-10), plus the lowercase-geohash hint |
| `TQ 30 800` | easting and northing have different lengths |
| `TE 12 34` | square `TE` is outside the National Grid |
| `SI 12 34` | the National Grid doesn't use the letter `I` |
| `HP 00 90` | `E 400500, N 1290500 is outside OSTN15 coverage` |
| `Easting: 750000, Northing: 1` | easting outside 0-700000 m |
| `lat=51 northing=1` | mixes latitude/longitude with easting/northing |

## Testing Strategy

- `tests/test_bng.py`: example tests per acceptance criterion: square origins, every digit form and precision, centre values, every error case, OS test points, coverage, the case-rule table, labeled eastings and northings, mixed CLI input and the stderr note.
- `tests/test_bng_properties.py`: Properties 1–4.
- OS test points. ETRS89 values come from OS's OSTN15 test input and OSGB36 values from its test output, as mirrored in the `lonlat_bng` repository's `test_inputs` folder:

| Point | Place | Easting | Northing | Latitude | Longitude |
| --- | --- | --- | --- | --- | --- |
| TP01 | Isles of Scilly | 91492.146 | 11318.804 | 49.92226394 | -6.29977752 |
| TP09 | London | 530624.974 | 178388.464 | 51.48936565 | -0.119925572 |
| TP22 | Flamborough Head | 525745.670 | 470703.214 | 54.11685144 | -0.077731332 |
| TP31 | St Kilda | 9587.909 | 899448.996 | 57.81351838 | -8.578544561 |
| TP40 | Foula, Shetland | 395999.668 | 1138728.951 | 60.13308092 | -2.073828228 |

- The `core-parser-hardening` suite runs unchanged. Any change to its expectations is a regression.
