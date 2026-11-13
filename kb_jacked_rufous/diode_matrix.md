# Jacked Rufous: diode matrix

How the 31 switches (30 keys + the encoder push) reach the XIAO nRF52840 Plus, and why the **rotated semi-charlieplex** was chosen. Everything here is a view of the same netlist in `ergogen/config.yaml`; the firmware side is `zmk/jacked_rufous.overlay`.

**Short version:** 7 scan pins + 1 wake pin (8 total, versus 12 for a plain matrix), 43 diodes, straight rails with no hop keys, and it runs on stock ZMK (`zmk,kscan-gpio-charlieplex`).

## 1. The options compared

![Design comparison](diode_matrix/01_comparison.svg)

| Design | Pins | Diodes | Sneak path | Wake | Stock ZMK | Verdict |
|---|---|---|---|---|---|---|
| Plain row x col | 12 | 31 | 2 drops | any pin | yes | most pins |
| Semi-charlieplex as built | 7+INT | 45 | 4 drops (array) | INT rail | yes | baseline |
| **Rotated semi-charlieplex** | 7+INT | **43** | 4 drops (array) | INT rail | yes | **chosen: straight rails** |
| Improved square + dual wake | 10 | 44 | 3-4 drops | INT bus | yes | alternative, on file |
| JDM + choke diodes | 8 | ~35 | choked | none (poll) | no | rejected: wireless |
| Round-robin | 7 | 31 | 1.3 V per diode needed | constant scan | yes | rejected: 3.3 V + battery |

## 2. How a scan works

![Scan principle](diode_matrix/02_scan_principle.svg)

- One pin P_a is driven HIGH. Every other pin is a floating input with a pull-down. **Nothing is ever driven LOW.**
- A pressed key (a, j) passes current through its own diode onto node K_j. A second (charlie) diode K_j to P_j lifts pin P_j, so the MCU reports the slot `RC(a, j)`.
- An interrupt diode K_j to INT lets any press wake the MCU from sleep.
- A key (a, j) needs a different from j, so a 7-pin set has 42 usable slots. 31 are used.

## 3. As built vs rotated

In the as-built board, four keys (c2r3, R c2r1, R c3r2, R thumb-in) had no free slot on their node and hopped to the K4 node. Each hop dragged a trace across the bridge.

![As-built board traces](diode_matrix/03_board_as_built.svg)

The rotation rule fixes that: **a row on node K_j drives from the pins that come after j.** The right half and the r3 / thumb rows shift one or more pins, K4 becomes unused, and every rail runs straight through its keys.

![Rotated board traces](diode_matrix/04_board_rotated.svg)

| | As built | Rotated |
|---|---|---|
| Array columns | 7 | 6 |
| Array diodes | 14 | 12 |
| Total diodes | 45 | 43 |
| Hop keys | 4 | 0 |

## 4. Which pin drives which node

![7x7 matrix grid](diode_matrix/05_matrix_grid.svg)

Rows are driven pins, columns are receiving nodes. Colour = node. The diagonal is impossible, the K4 column is empty, and 11 slots stay free. This grid is exactly the 49-cell `zmk,matrix-transform` in the overlay.

## 5. MCU pin map

![MCU pin map](diode_matrix/06_pin_map.svg)

All seven drive pins stay on the MCU. P4 keeps a pad (D6) even though it has no array land.

## 6. Why the array diodes matter

![Sneak paths](diode_matrix/07_sneak_paths.svg)

Pressing k(a,m) and k(m,b) while scanning (a,b) opens a path through the idle node m. With one diode per switch that path has two diode drops and looks exactly like a real press, giving a ghost key. The array diodes make it four drops.

![Voltage ladder](diode_matrix/08_voltage_ladder.svg)

At 3.3 V a four-drop sneak lands at 1.3-1.5 V, well under VIH (2.31 V). A genuine press clears VIH by about 40 mV with 1N4148-class silicon diodes. Do not use Schottky diodes: they raise every sneak level and leakage.

## 7. State and risks

- **Netlist:** audited (31 unique pairs, 43 diodes, no K4, no diagonals).
- **Routes:** left half and mirror arms R4, R6, R8 are routed. Mirror arms R1, R2, R3, R5, R7 need hand-routing in KiCad.
- **ZMK slot count:** zmk.dev says (n-1)(n-2) slots with INT; the code gives n(n-1) = 42. If your pinned release follows the docs, the encoder push at RC(5,6) is the only key affected.
- **Unverified:** overlay property names and pad-to-GPIO constants (no ZMK checkout here).
