# Geo Comparator

Command-line tool that computes the geodesic (WGS-84) distance between two geographic coordinates, accepting several common input formats.

## Features

- Geodesic distance via [geopy](https://geopy.readthedocs.io/) (WGS-84 ellipsoid)
- Auto-detects the input format — no flags needed
- British National Grid input, converted with Ordnance Survey's OSTN15 transformation
- Output in kilometers, meters, miles, and nautical miles
- CLI arguments or interactive prompts
- Clear error messages and non-zero exit code on invalid input

## Supported formats

| Format | Example |
| --- | --- |
| Decimal degrees | `48.8566, 2.3522`, `48.8566; 2.3522` or `40.7128 -74.0060` |
| Labeled | `Latitude: 51.0407754, Longitude: -1.7588855` or `lat=51.04 lng=-1.75` |
| DMS (degrees/minutes/seconds) | `40°26'46"N 79°58'56"W` |
| Degrees decimal minutes | `40°26.767'N 79°58.933'W` |
| Geohash | `u09tvw0f` |
| British National Grid reference | `TQ 30 80` or `TG5140913177` |
| British National Grid easting/northing | `Easting: 530500, Northing: 180500` |

Labels are order-independent (`Longitude: ..., Latitude: ...` works) and accept `lat`, `latitude`, `lon`, `long`, `longitude`, `lng`, plus `easting` and `northing` for the British National Grid, followed by `:`, `=` or a space. Labeled values can be separated by a comma, a semicolon or just a space.

## British National Grid

Ordnance Survey grid references and eastings/northings (OSGB36, EPSG:27700) are converted to WGS-84 with Ordnance Survey's OSTN15 transformation, via [convertbng](https://pypi.org/project/convertbng/), before the distance is measured.

- **Grid references**: two letters for the 100 km square, then 2, 4, 6, 8 or 10 digits, with or without spaces: `TQ38`, `TQ 30 80`, `NN 166 712`, `TG 51409 13177`.
- **Centre of the square**: a reference names a square 10 km, 1 km, 100 m, 10 m or 1 m across, and the tool uses its centre. Converters that use the south-west corner differ by up to half the square's diagonal, about 700 m for a 4-digit reference.
- **Eastings/northings**: label both values, in metres, in any order: `Easting: 530500, Northing: 180500` or `northing=180500 easting=530500`. Unlabeled pairs are always read as latitude/longitude.
- **Grid reference or geohash?** Uppercase letters mean a grid reference and lowercase a geohash: `TQ3080` is in central London, `tq3080` is a geohash in north-east Iran. When lowercase input would also work as a grid reference, the tool prints a note to stderr.
- **Coverage**: OSTN15 covers the grid up to 1,250 km north of its origin, which includes all of Great Britain and its islands. Positions outside it, such as `HP 00 90`, are rejected.
- **Accuracy**: OSTN15 is Ordnance Survey's official transformation. It works in ETRS89, which the tool treats as WGS-84; the two differ by under a metre.
- **Distances** stay geodesic on WGS-84, even between two grid references: `TQ 30 80` to `TQ 31 80` is 1,000.2 m, not the 1,000 m grid distance.

## Requirements

- Python 3.11+
- [geopy](https://pypi.org/project/geopy/)
- [pygeohash](https://pypi.org/project/pygeohash/)
- [convertbng](https://pypi.org/project/convertbng/), which installs NumPy

Exact versions are pinned in `requirements.txt`.

## Installation

```powershell
# recommended: use a virtual environment
python -m venv .venv
.venv\Scripts\Activate.ps1

pip install -r requirements.txt
```

## Usage

```powershell
# two coordinates as arguments (quote each one)
python geo_compare.py "48.8566, 2.3522" "40.7128, -74.0060"

# mixed formats
python geo_compare.py "Latitude: 51.0407754, Longitude: -1.7588855" "u09tvw0f"

# British National Grid
python geo_compare.py "TQ 30 80" "51.5074, -0.1278"

# no arguments: interactive prompts
python geo_compare.py
```

Example output:

```text
Point 1: 48.856600, 2.352200
Point 2: 40.712800, -74.006000
Distance:
  5,852.935 km
  5,852,935.3 m
  3,636.845 mi
  3,160.332 nmi
```

### Exit codes

| Code | Meaning |
| --- | --- |
| 0 | Success |
| 1 | Invalid or unparseable coordinate, or no coordinate entered at a prompt |
| 2 | Invalid command-line usage (e.g. more than two coordinates) |
| 130 | Cancelled with Ctrl+C at a prompt |

## Using as a library

```python
from geo_compare import parse_coordinate
from geopy.distance import geodesic

p1 = parse_coordinate("40°26'46\"N 79°58'56\"W")
p2 = parse_coordinate("48.8566, 2.3522")
p3 = parse_coordinate("TQ 30 80")  # British National Grid, returned as WGS-84 (lat, lon)
print(geodesic(p1, p2).kilometers)
```

## Validation rules

- Latitude must be within ±90°, longitude within ±180°
- Minutes and seconds must be in `[0, 60)`
- Only the last component may have decimals: `40°26.767'` is fine, `40.5°30'` is rejected
- A value may use a sign **or** a hemisphere letter, not both (`-40°N` and `-0°7'39"W` are rejected as ambiguous)
- Each axis may be labeled only once (`lat=1, lat=2, lon=3` is rejected)
- Geohashes must be 4–12 base32 characters with at least one letter, so digit-only input such as `1234` is rejected
- Grid references need 2, 4, 6, 8 or 10 digits; eastings must be within 0–700000 m and northings within 0–1300000 m
- Degree-sign look-alikes (`º`, `˚`, `⁰`) and curly/prime quotes are accepted in place of `°`, `'` and `"`

## Troubleshooting

- **`Import "geopy" could not be resolved`** — dependencies not installed; run `pip install -r requirements.txt` in the active environment.
- **PowerShell eats the `"` in DMS strings** — escape inner quotes with a backtick: `"40°26'46`"N 79°58'56`"W"`.
- **`Hemisphere 'E' is not valid for latitude`** — the coordinate is in lon/lat order; use labels or swap the values.
- **A grid reference lands somewhere unexpected, such as Iran** — lowercase letters are read as a geohash; write `TQ3080`, not `tq3080`.
- **`... is outside OSTN15 coverage`** — the position is beyond the area Ordnance Survey's transformation covers, offshore or more than 1,250 km north of the grid origin.
