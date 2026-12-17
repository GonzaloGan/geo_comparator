# Implementation Plan

Tests are deferred to a later feature. Test-writing tasks are marked optional (`*`) and not done. The fixes were checked by hand against every example in the requirements. `requirements-dev.txt` and `pytest.ini` exist locally but aren't committed.

- [x] 1. Set up the test harness
  - Pin `requirements.txt` to `geopy==2.5.0` and `pygeohash==3.5.1`.
  - Add `requirements-dev.txt` (`-r requirements.txt`, `pytest==9.2.0`, `hypothesis==6.177.0`) and `pytest.ini` (`testpaths = tests`, `pythonpath = .`).
  - Install with `.venv\Scripts\python.exe -m pip install -r requirements-dev.txt`.
  - _Requirements: 9.1, 9.3, 9.4_

- [ ]* 2. Lock in current behaviour
  - [ ]* 2.1 Write characterization tests for the parser in `tests/test_parse.py`
    - Parametrized cases: decimal pairs (comma, whitespace), hemisphere prefix and suffix, the N/S-then-E/W split, wrong-axis letter, DMS and DDM with symbols and spaces, look-alike symbols, minutes/seconds range, too many components, labeled input with comma or semicolon in both orders, `:`/`=`/space after labels, single-axis label error, geohash in both cases, range errors, empty input, `ValueError` as the only exception type.
    - Don't characterize uppercase strings that look like grid references (e.g. `TQ3080`); `bng-support` changed their meaning.
    - _Requirements: 1.1, 1.2, 1.5, 1.6, 1.7, 2.1, 2.2, 2.3, 3.1, 3.2, 3.3, 3.5, 4.1, 4.2, 4.5, 5.1, 8.1, 8.2_
  - [ ]* 2.2 Write characterization tests for the CLI in `tests/test_cli.py`
    - Arguments without prompts, prompts via a monkeypatched `input`, `Error:` on stderr with exit 1, argparse exit 2, the Paris–New York output from Requirement 6.2, and one subprocess run of `geo_compare.py`.
    - _Requirements: 6.1, 6.2, 7.1, 7.2, 7.3, 7.6_
  - [ ]* 2.3 Write the property test for decimal pairs
    - **Property 1: Decimal pairs round-trip**
    - **Validates: Requirements 1.1, 1.2, 1.3**

- [x] 3. Fix D1: `-0` degrees lose their sign
  - [ ]* 3.1 Write regression tests
    - `51°30'26"N, -0°7'39"` and `51 30 26, -0 7 39` give longitude `-0.1275`; `-0°7'39"W` raises the ambiguity error.
    - **Property 2: DMS round-trips with its sign**
    - **Property 3: Sign and hemisphere letter are exclusive**
    - _Requirements: 2.4, 2.5_
  - [x] 3.2 Use `math.copysign` for the sign and the ambiguity check in `_parse_angle`
    - _Requirements: 2.4, 2.5_

- [x] 4. Fix D2 and D3: labeled values
  - [ ]* 4.1 Write regression tests
    - `lat=51.04 lng=-1.75`, `Latitude: 51.04 Longitude: -1.75` and `lat 40 26 46 N lon 79 58 56 W` parse; `lat=1, lat=2, lon=3` raises a duplicate error; `lat=51,04 lon=2` raises quoting `51,04`.
    - **Property 4: Labeled input ignores order and punctuation**
    - _Requirements: 4.3, 4.4, 4.6, 4.7_
  - [x] 4.2 Replace the `LABELED_RE.findall` block with `_split_labeled` (label table and `finditer`)
    - _Requirements: 4.1, 4.2, 4.3, 4.4, 4.5, 4.6, 4.7_

- [x] 5. Fix D4: digit-only strings decoded as geohashes
  - [ ]* 5.1 Write regression tests
    - `1234` and `530000` raise `ValueError`; `u09tvw0f` and `U09TVW0F` still decode.
    - **Property 6: Digit-only strings are never geohashes**
    - _Requirements: 5.1, 5.2_
  - [x] 5.2 Add `_is_geohash` and use it in `parse_coordinate`
    - _Requirements: 5.2_

- [x] 6. Fix D5: decimals in a non-final component
  - [ ]* 6.1 Write regression tests
    - `40.5°30'N, 2°E` and `40°26.5'30"N, 2°E` raise; `40°26.767'N 79°58.933'W` and `40°26'46.5"N, 2°E` still parse.
    - **Property 5: Only the last component may have decimals**
    - _Requirements: 3.4_
  - [x] 6.2 Add the `is_integer()` check to `_parse_angle`
    - _Requirements: 3.4_

- [x] 7. Fix D6: semicolon separator
  - [ ]* 7.1 Write regression tests
    - `48.8566; 2.3522` parses; `40,5; 3,2` raises quoting `40,5`.
    - _Requirements: 1.3, 1.4_
  - [x] 7.2 Move pair splitting into `_split_pair` with the semicolon, comma, N/S-then-E/W, two-token order
    - _Requirements: 1.3, 1.4_

- [x] 8. Fix D7: tracebacks at the prompt
  - [ ]* 8.1 Write regression tests
    - An `input` stub raising `EOFError` gives `Error: no coordinate entered` on stderr, exit 1 and no traceback; one raising `KeyboardInterrupt` gives exit 130.
    - _Requirements: 7.4, 7.5_
  - [x] 8.2 Guard both `input()` calls in `main()`
    - _Requirements: 7.4, 7.5_

- [x] 9. Update the README
  - Replace the example output with what the tool prints (D8), list exit codes 0, 1, 2 and 130, and document the new rules.
  - _Requirements: 10.1, 10.2, 10.3_
  - [ ]* 9.1 Add a section on installing dev dependencies and running the tests (with the testing feature)
    - _Requirements: 10.4_

- [x] 10. Checkpoint: README commands checked by hand
  - Every README command prints what the README shows. Running the full suite with `.venv\Scripts\python.exe -m pytest` waits for the testing feature.
  - _Requirements: 9.2_
