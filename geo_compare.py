#!/usr/bin/env python3
"""Compare two geographic coordinates and print the geodesic distance between them.

Accepted formats:
  - Decimal degrees:            48.8566, 2.3522   |   48.8566; 2.3522   |   40.7128 -74.0060
  - Labeled:                    Latitude: 51.0407754, Longitude: -1.7588855   |   lat=51.04 lng=-1.75
  - DMS:                        40°26'46"N 79°58'56"W
  - Degrees decimal minutes:    40°26.767'N 79°58.933'W
  - Geohash:                    u09tvw0f
  - British National Grid:      TQ 30 80   |   Easting: 530500, Northing: 180500
"""

import argparse
import math
import re
import sys

import pygeohash
from convertbng.cutil import convert_lonlat
from geopy.distance import geodesic

GEOHASH_RE = re.compile(r"^[0-9bcdefghjkmnpqrstuvwxyz]{4,12}$", re.IGNORECASE)

# label -> axis; each labeled value runs up to the next label, e.g. "lat=51.04 lng=-1.75"
_LABEL_AXES = {
    "latitude": "lat",
    "lat": "lat",
    "longitude": "lon",
    "long": "lon",
    "lon": "lon",
    "lng": "lon",
    "eastings": "e",
    "easting": "e",
    "northings": "n",
    "northing": "n",
}
_AXIS_NAMES = {"lat": "latitude", "lon": "longitude", "e": "easting", "n": "northing"}
_LABEL_RE = re.compile(
    r"\b(" + "|".join(sorted(_LABEL_AXES, key=len, reverse=True)) + r")\b\s*[:=]?\s*",
    re.IGNORECASE,
)

# British National Grid: two letters name a 100 km square (A-Z without I, in 5x5 blocks),
# followed by 2-10 digits split evenly between easting and northing, e.g. "TQ 30 80".
# ASCII classes on purpose: re.IGNORECASE would also accept look-alikes such as the Kelvin sign.
_GRID_LETTERS = "ABCDEFGHJKLMNOPQRSTUVWXYZ"
_GRID_REF_RE = re.compile(r"[HJNOSThjnost][A-Za-z][0-9\s]*[0-9][0-9\s]*")
_GRID_LIMITS = {"e": 700_000, "n": 1_300_000}  # extent of the National Grid in metres

# unicode variants of degree/minute/second marks
_SYMBOL_MAP = str.maketrans({
    "\u00ba": "°",   # masculine ordinal indicator (º), common on Spanish keyboards
    "\u02da": "°",   # ring above
    "\u2070": "°",   # superscript zero
    "\u2032": "'",   # prime
    "\u2019": "'",   # right single quote
    "\u2018": "'",   # left single quote
    "\u02b9": "'",
    "\u2033": '"',   # double prime
    "\u201c": '"',
    "\u201d": '"',
    "\u02ba": '"',
})


def _normalize(text: str) -> str:
    return text.translate(_SYMBOL_MAP).strip()


def _parse_angle(part: str, is_lat: bool) -> float:
    axis = "latitude" if is_lat else "longitude"
    allowed_hemis = "NS" if is_lat else "EW"
    part = part.strip()
    if not part:
        raise ValueError(f"Empty {axis} value")

    hemi = None
    if part[0].upper() in "NSEW":
        hemi, part = part[0].upper(), part[1:].strip()
    elif part[-1].upper() in "NSEW":
        hemi, part = part[-1].upper(), part[:-1].strip()
    if hemi and hemi not in allowed_hemis:
        raise ValueError(f"Hemisphere '{hemi}' is not valid for {axis}")

    # unify DMS/DDM/decimal into space-separated numbers
    cleaned = re.sub(r"[°'\"]", " ", part)
    tokens = cleaned.split()
    if not 1 <= len(tokens) <= 3:
        raise ValueError(f"Cannot parse {axis} from '{part}'")

    try:
        numbers = [float(t) for t in tokens]
    except ValueError:
        raise ValueError(f"Cannot parse {axis} from '{part}'") from None

    # only the last component may have decimals: 40°26.767' is fine, 40.5°30' is not
    if any(not n.is_integer() for n in numbers[:-1]):
        raise ValueError(f"Only the last component of {axis} '{part}' may have decimals")

    degrees, minutes, seconds = (numbers + [0.0, 0.0])[:3]
    # copysign catches "-0" too, which compares equal to 0 but still means south/west
    negative = math.copysign(1.0, degrees) < 0
    if hemi and negative:
        raise ValueError(f"Ambiguous {axis}: both negative sign and hemisphere '{hemi}'")
    if minutes < 0 or minutes >= 60 or seconds < 0 or seconds >= 60:
        raise ValueError(f"Minutes/seconds out of range in {axis} '{part}'")

    sign = -1.0 if negative or hemi in ("S", "W") else 1.0
    value = sign * (abs(degrees) + minutes / 60.0 + seconds / 3600.0)

    limit = 90.0 if is_lat else 180.0
    if not -limit <= value <= limit:
        raise ValueError(f"{axis.capitalize()} {value} out of range ±{limit}")
    return value


def _split_labeled(s: str) -> dict[str, str] | None:
    """Map each labeled axis to its value text, or return None when s has no labels."""
    matches = list(_LABEL_RE.finditer(s))
    if not matches:
        return None
    values: dict[str, str] = {}
    ends = [m.start() for m in matches[1:]] + [len(s)]
    for match, end in zip(matches, ends):
        axis = _LABEL_AXES[match.group(1).lower()]
        if axis in values:
            raise ValueError(f"{_AXIS_NAMES[axis].capitalize()} is labeled more than once")
        values[axis] = s[match.end():end].strip().rstrip(",;").strip()
    return values


def _parse_metres(value: str, axis: str) -> float:
    name, limit = _AXIS_NAMES[axis], _GRID_LIMITS[axis]
    try:
        metres = float(value)
    except ValueError:
        raise ValueError(f"Cannot parse {name} from '{value}'") from None
    if not 0 <= metres <= limit:
        raise ValueError(f"{name.capitalize()} {value} is outside the National Grid (0-{limit} m)")
    return metres


def _parse_labeled(values: dict[str, str], text: str) -> tuple[float, float]:
    axes = set(values)
    if axes == {"lat", "lon"}:
        return _parse_angle(values["lat"], True), _parse_angle(values["lon"], False)
    if axes == {"e", "n"}:
        return _osgb36_to_wgs84(_parse_metres(values["e"], "e"), _parse_metres(values["n"], "n"))
    if axes & {"lat", "lon"} and axes & {"e", "n"}:
        raise ValueError(f"Labeled coordinate mixes latitude/longitude with easting/northing: '{text}'")
    if axes & {"e", "n"}:
        raise ValueError(f"Labeled coordinate needs both easting and northing: '{text}'")
    raise ValueError(f"Labeled coordinate needs both latitude and longitude: '{text}'")


def _is_geohash(s: str) -> bool:
    # digit-only strings such as "1234" or a bare easting are not treated as geohashes
    return GEOHASH_RE.fullmatch(s) is not None and not s.isdigit()


def _is_bng_shaped(s: str) -> bool:
    """True for two letters that can start a grid reference followed only by digits and spaces."""
    return _GRID_REF_RE.fullmatch(s) is not None


def _square_origin(letters: str) -> tuple[int, int]:
    """South-west corner, in metres, of the 100 km square named by two grid letters."""
    square = letters.upper()
    if "I" in square:
        raise ValueError(f"Grid square '{square}' is not valid: the National Grid doesn't use the letter I")
    first, second = (_GRID_LETTERS.find(c) for c in square)
    if square[0] not in "HJNOST" or second < 0:
        raise ValueError(f"Grid square '{square}' is outside the National Grid")
    # the first letter picks a 500 km square, the second a 100 km square inside it, counted from SV
    e100 = ((first - 2) % 5) * 5 + second % 5
    n100 = (19 - (first // 5) * 5) - second // 5
    if not (0 <= e100 <= 6 and 0 <= n100 <= 12):
        raise ValueError(f"Grid square '{square}' is outside the National Grid")
    return e100 * 100_000, n100 * 100_000


def _parse_grid_ref(ref: str) -> tuple[float, float]:
    """Easting and northing, in metres, of the centre of the square a grid reference names."""
    ref = ref.strip()
    e0, n0 = _square_origin(ref[:2])
    groups = ref[2:].split()
    if len(groups) == 1 and len(groups[0]) % 2 == 0:
        half = len(groups[0]) // 2
        e_digits, n_digits = groups[0][:half], groups[0][half:]
    elif len(groups) == 2 and len(groups[0]) == len(groups[1]):
        e_digits, n_digits = groups
    elif len(groups) == 2:
        raise ValueError(f"Grid reference '{ref}' has easting and northing of different lengths")
    elif len(groups) > 2:
        raise ValueError(f"Grid reference '{ref}' needs its digits in one block or two groups")
    else:
        e_digits = n_digits = ""  # odd number of digits, rejected below
    if not 1 <= len(e_digits) <= 5:
        raise ValueError(f"Grid reference '{ref}' needs 2, 4, 6, 8 or 10 digits")
    size = 10 ** (5 - len(e_digits))  # width of the referenced square in metres
    return e0 + int(e_digits) * size + size / 2, n0 + int(n_digits) * size + size / 2


def _osgb36_to_wgs84(easting: float, northing: float) -> tuple[float, float]:
    """Convert an OSGB36 easting/northing to WGS-84 (lat, lon) with Ordnance Survey's OSTN15."""
    lons, lats = convert_lonlat([easting], [northing])  # convertbng returns longitudes first
    lat, lon = float(lats[0]), float(lons[0])
    if math.isnan(lat) or math.isnan(lon):
        raise ValueError(f"E {easting:.0f}, N {northing:.0f} is outside OSTN15 coverage")
    return lat, lon


def _split_pair(s: str) -> tuple[str, str] | None:
    """Split unlabeled text into latitude and longitude parts, or return None."""
    for separator in (";", ","):
        if separator in s:
            lat_s, lon_s = s.split(separator, 1)
            return lat_s, lon_s
    m = re.fullmatch(r"(.*?[NSns])\s+(.*?[EWew])", s)
    if m:
        return m.group(1), m.group(2)
    tokens = s.split()
    if len(tokens) != 2:
        return None
    return tokens[0], tokens[1]


def parse_coordinate(text: str) -> tuple[float, float]:
    """Parse a coordinate string in any supported format into WGS-84 (lat, lon)."""
    s = _normalize(text)
    if not s:
        raise ValueError("Empty coordinate")

    labeled = _split_labeled(s)
    if labeled is not None:
        return _parse_labeled(labeled, text)

    # uppercase grid letters mean BNG even when the text is also a valid geohash ("TQ3080")
    bng_shaped = _is_bng_shaped(s)
    if bng_shaped and s[:2].isupper():
        try:
            return _osgb36_to_wgs84(*_parse_grid_ref(s))
        except ValueError as exc:
            if _is_geohash(s):
                raise ValueError(f"{exc}; for a geohash, write it in lowercase") from None
            raise

    if _is_geohash(s):
        lat, lon = pygeohash.decode(s)
        return float(lat), float(lon)

    # lowercase grid references that can't be geohashes, e.g. "tq 30 80"
    if bng_shaped:
        return _osgb36_to_wgs84(*_parse_grid_ref(s))

    pair = _split_pair(s)
    if pair is None:
        raise ValueError(f"Cannot parse coordinate '{text}'")
    return _parse_angle(pair[0], True), _parse_angle(pair[1], False)


def _grid_ref_suggestion(text: str) -> str | None:
    """Uppercase form of input that was decoded as a geohash but also works as a grid reference."""
    s = _normalize(text)
    if not _is_bng_shaped(s) or s[:2].isupper() or not _is_geohash(s):
        return None
    try:
        _osgb36_to_wgs84(*_parse_grid_ref(s))
    except ValueError:
        return None
    return s.upper()


def format_distance(point1: tuple[float, float], point2: tuple[float, float]) -> str:
    d = geodesic(point1, point2)
    return (
        f"Point 1: {point1[0]:.6f}, {point1[1]:.6f}\n"
        f"Point 2: {point2[0]:.6f}, {point2[1]:.6f}\n"
        f"Distance:\n"
        f"  {d.kilometers:,.3f} km\n"
        f"  {d.meters:,.1f} m\n"
        f"  {d.miles:,.3f} mi\n"
        f"  {d.nautical:,.3f} nmi"
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Compute the geodesic distance between two coordinates. Supports decimal degrees, "
        "DMS, degrees decimal minutes, geohash and British National Grid references.",
    )
    parser.add_argument("coord1", nargs="?", help='first coordinate, e.g. "48.8566, 2.3522"')
    parser.add_argument("coord2", nargs="?", help="second coordinate, e.g. \"40°26'46\\\"N 79°58'56\\\"W\"")
    args = parser.parse_args(argv)

    try:
        coord1 = args.coord1 or input("Enter first coordinate: ")
        coord2 = args.coord2 or input("Enter second coordinate: ")
    except EOFError:
        print("Error: no coordinate entered", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print(file=sys.stderr)
        return 130

    try:
        point1 = parse_coordinate(coord1)
        point2 = parse_coordinate(coord2)
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    for coord in (coord1, coord2):
        suggestion = _grid_ref_suggestion(coord)
        if suggestion:
            print(
                f"Note: '{coord.strip()}' was read as a geohash. For a grid reference, write '{suggestion}'.",
                file=sys.stderr,
            )

    print(format_distance(point1, point2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
