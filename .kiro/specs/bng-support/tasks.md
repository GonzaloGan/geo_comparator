# Implementation Plan

Start after every task in `core-parser-hardening` is complete.

Tests are deferred to a later feature. Test-writing tasks are marked optional (`*`) and not done. Every example in the requirements, including the five OS test points, was checked by hand.

- [x] 1. Add the dependency
  - Add `convertbng==2.0.0` to `requirements.txt` and install it into `.venv`.
  - Confirm `convert_lonlat([530500], [180500])` returns about (-0.120944, 51.508370), longitude first.
  - _Requirements: 6.1_

- [x] 2. Parse grid references to easting and northing
  - [ ]* 2.1 Write tests for `_square_origin` and `_parse_grid_ref`
    - Origins for SV, TQ, TG, NN and HP; one-block and two-group forms at every precision; centres `TQ 30 80` → (530500, 180500) and `TG 51409 13177` → (651409.5, 313177.5); errors for `TQ308`, `TQ 30 800`, `TQ 3 0 8 0`, 12 digits, `TE 12 34`, `SI 12 34` and `AB 12 34`.
    - **Property 1: Grid references round-trip**, using the picture-based letter oracle
    - _Requirements: 1.1, 1.2, 1.3, 1.4, 1.5, 1.6, 1.7, 1.8_
  - [x] 2.2 Implement `_GRID_LETTERS`, `_square_origin` and `_parse_grid_ref`
    - _Requirements: 1.1, 1.2, 1.3, 1.4, 1.5, 1.6, 1.7, 1.8_

- [x] 3. Convert OSGB36 to WGS-84
  - [ ]* 3.1 Write tests for `_osgb36_to_wgs84`
    - TP01, TP09, TP22, TP31 and TP40 within 1e-6 degrees; (400500, 1290500) raises the coverage error; results are plain `float`.
    - _Requirements: 4.1, 4.2, 4.3_
  - [x] 3.2 Implement `_osgb36_to_wgs84` with the NaN check
    - _Requirements: 4.1, 4.3_

- [x] 4. Wire grid references into `parse_coordinate` with the case rule
  - [ ]* 4.1 Write tests
    - `TQ3080` → about (51.508, -0.121); `TQ308` raises with the lowercase hint; `tq3080` and `Tq3080` → geohash, about (35.247, 57.662); `tq 30 80` and `so3080` → BNG; `u09tvw0f`, `U09TVW0F` and DMS input unchanged; `HP 00 90` raises the coverage error.
    - **Property 2: Uppercase grid-reference-shaped text never becomes a geohash**
    - **Property 3: Lowercase geohashes are unchanged**
    - _Requirements: 3.1, 3.2, 3.3, 3.4, 3.6, 4.3, 4.4_
  - [x] 4.2 Add `_is_bng_shaped` and the two BNG branches in `parse_coordinate`
    - _Requirements: 3.1, 3.2, 3.3, 3.4, 3.6, 4.4_

- [x] 5. Labeled eastings and northings
  - [ ]* 5.1 Write tests
    - Both orders and every separator; decimals kept; missing, duplicate and mixed labels raise; out-of-range values raise; `Easting: 530,500, Northing: 180500` raises quoting `530,500`.
    - **Property 4: Labeled eastings and northings ignore order and punctuation**
    - _Requirements: 2.1, 2.2, 2.3, 2.4, 2.5, 2.6_
  - [x] 5.2 Extend `_LABEL_AXES` and `parse_coordinate` with the easting/northing kind
    - _Requirements: 2.1, 2.2, 2.3, 2.4, 2.5, 2.6_

- [x] 6. CLI note for lowercase look-alikes
  - [ ]* 6.1 Write tests
    - `tq3080` prints the note to stderr with unchanged stdout and exit code 0; `u09tvw0f` and `TQ3080` print no note.
    - _Requirements: 3.5_
  - [x] 6.2 Print the note from `main()`
    - _Requirements: 3.5_

- [ ]* 7. Write mixed-input CLI tests
  - `"TQ 30 80"` vs `"51.5074, -0.1278"` is about 488 m; `"TQ 30 80"` vs `"TQ 31 80"` is between 1000.1 and 1000.3 m; BNG vs geohash; labeled eastings/northings vs DMS. (Both distances checked by hand: 488.1 m and 1,000.2 m.)
  - _Requirements: 5.1, 5.2_

- [x] 8. Update the README
  - Python 3.11+, the NumPy note, format-table rows for grid references and eastings/northings, a BNG section (case rule, centre of square, coverage, accuracy, ETRS89 treated as WGS-84), and troubleshooting entries for `tq3080` and coverage errors.
  - _Requirements: 6.2, 6.3_

- [x] 9. Checkpoint: README commands checked by hand
  - The README's BNG examples print what the README shows. Running both specs' test suites waits for the testing feature.
  - _Requirements: 6.4_
