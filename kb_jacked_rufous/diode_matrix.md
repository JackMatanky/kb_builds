# Jacked Rufous: diode matrix

This guide explains how the 31 switches (30 keys plus the encoder push) reach the XIAO nRF52840 Plus, and why the board uses the **rotated semi-charlieplex**. The figures only show structure and labels. The reasoning is in the text.

The netlist lives in `ergogen/config.yaml`. The firmware side is `zmk/jacked_rufous.overlay`.

![Keyboard overview: every key coloured by its node](assets/00_overview.svg)

**The whole matrix on the board.** Each key is coloured by the node it connects to (the colour of its array pad at the bottom): K1 red, K7 purple, K6 blue on the left; K2 orange, K3 yellow, K5 teal on the right. The label gives its position and `drive pin - node`: `c3 r1 / P3-K6` means column 3, row 1, driven from P3 and received on node K6. Keys of one colour share a node, so one colour is one row of the matrix. The rest of this guide explains how that wiring works, and why it is built this way.

**Summary**

- 7 scan pins plus 1 wake pin: 8 pins, versus 12 for a plain row x column matrix.
- 43 diodes: 31 key diodes, 6 charlie diodes, 6 interrupt diodes.
- Every rail runs straight through its keys. There are no hop keys.
- It works with stock ZMK (`zmk,kscan-gpio-charlieplex`), so no custom scan driver is needed.

## 1. The options compared

![Design comparison: diodes per design](assets/01_comparison.svg)

**How to read it.** Each bar is the total diode count; the grey caption under each name is the pin count. Green is the chosen design, orange the on-file alternative, grey the rest. Pin count and diode count trade against each other, which is why neither bar alone ranks the designs.


The bars show diode count. Fewer pins usually costs more diodes, so the question is what each design risks in exchange.

| Design | Pins | Diodes | Sneak path | Wake | Stock ZMK | Verdict |
|---|---|---|---|---|---|---|
| Plain row x col | 12 | 31 | 2 drops | any pin | yes | simplest, most pins |
| Semi-charlieplex as built | 7+INT | 45 | 4 drops (array) | INT rail | yes | baseline |
| **Rotated semi-charlieplex** | 7+INT | **43** | 4 drops (array) | INT rail | yes | **chosen** |
| Improved square + dual wake | 10 | 44 | 3-4 drops | INT bus | yes | kept on file as an alternative |
| JDM + choke diodes | 8 | about 35 | choked by an extra diode | none, must poll | no | rejected: bad for a wireless board |
| Round-robin | 7 | 31 | needs 1.3 V per diode | constant scan | yes | rejected: no diode gives that at 3.3 V on battery |

Plain matrix is the only option with fewer diodes, and it costs 4 more pins. The rotated design is the cheapest one that is still fully supported by stock ZMK and still wakes from sleep.

## 2. How a scan works

![Scan principle](assets/02_scan_principle.svg)

**Legend.** Red box: the pin being driven HIGH. Green box: the pin being sensed. Black arrows: diodes (current flows the way they point). Purple dot: the shared node K_j for one row of keys. Purple box and dashed line: the wake path. The diagram shows one key; the real board repeats it for each of the six array nodes.


1. **Drive.** One pin, P_a, goes HIGH. Every other pin is a floating input with a pull-down. Nothing is ever driven LOW.
2. **Press.** A pressed key k(a, j) passes current through its own diode onto the shared node K_j.
3. **Sense.** The charlie diode from K_j to P_j lifts pin P_j. The MCU sees P_j high while P_a was driven, and reports the slot `RC(a, j)`.
4. **Wake.** The interrupt diode from K_j to INT also goes high. While the MCU sleeps, all pins sit HIGH with a level interrupt on INT, so any press wakes it.

**Where the pin saving comes from.** A plain matrix has separate row and column pins. Here the same 7 pins are both the driven rows and the sensed columns (one column per node). A key (a, j) cannot exist when a = j, so the diagonal is empty and 7 pins give 7 x 6 = 42 slots. This board uses 31 of them.

## 3. As built vs rotated

![As-built board traces](assets/03_board_as_built.svg)

**Legend.** Each coloured line is one node rail: K6 blue, K7 purple, K1 red on the left; K2 orange, K3 yellow, K5 teal on the right. Labels read `drive pin - node` (for example `P2-K6`). Green dashed boxes and lines are the four hop keys, all landing on the K4 pad. The small boxes at the bottom are the array pads, K1 to K7, plus the INT line from the MCU.


In the as-built board, every key on node K_j must use a drive pin other than P_j. Four keys had no free pin left on their node: the left c2 r3 key, the right c2 r1 key, the right c3 r2 key and the right thumb-in key. Each one was moved to the K4 node, and each of those "hop" keys dragged a trace across the bridge to the K4 array pad. These are the green dashed lines in the figure.

![Rotated board traces](assets/04_board_rotated.svg)

**What changed from the previous figure.** The green dashed boxes are gone, so every label now matches its own rail colour. There is no K4 pad at all. Labels changed on the right half (`P3-K2` instead of `P1-K2`, and so on), on the left r3 keys (`P2-K1`, `P3-K1`, `P4-K1`) and on both thumb clusters. The thin dotted grey lines join the two P1 islands.


The fix is a rotation rule: **a row on node K_j drives from the pins that come after j.** That shifts the right-half rows and the left r3 and thumb rows by one or more pins. K4 then has no keys, so its array column (the charlie diode and the interrupt diode) is deleted, not left idle, and every rail ends at its own array pad.

One side effect: net P1 now has two islands (the left c1 column, and the right c4 r3 and c5 r2 keys). They are joined at the MCU, so nothing is disconnected, but it shows as a dashed link in the figure.

| | As built | Rotated |
|---|---|---|
| Array columns | 7 | 6 |
| Array diodes | 14 | 12 |
| Total diodes | 45 | 43 |
| Hop keys | 4 | 0 |
| Drive pins | 7 + INT | 7 + INT |

The pin count does not change. The rotation saves diodes and trace detours, not MCU pins.

## 4. Which pin drives which node

![7x7 matrix grid](assets/05_matrix_grid.svg)

**Legend.** Coloured cells are used slots. Each shows the key name and its logical position number (0-30) in the ZMK keymap. Grey is the diagonal, and white is a free slot. The K4 column is white throughout because no key uses that node.


Read the grid as `RC(row, col)`: the row is the pin being driven, the column is the node that receives it. Colour shows the node.

- The grey diagonal is impossible by construction.
- The K4 column is empty, which is the whole point of the rotation. It is shown only to keep the 7x7 shape of the transform; there is no K4 diode or pad on the board.
- 11 off-diagonal slots are free (42 - 31).
- The encoder push shares node K7 with the left r2 keys and is driven from P6, slot `RC(5,6)`.

This grid is the 49-cell `zmk,matrix-transform` in the overlay, cell for cell.

## 5. MCU pin map

![MCU pin map](assets/06_pin_map.svg)

**Legend.** Blue lines link an MCU pad (left) to the drive net it carries (right). The purple line is the wake net.


| Pad | Net | Drives |
|---|---|---|
| D0 | P1 | left c1 column; right c4 r3, c5 r2 |
| D3 | P2 | left c2 column and r3; right thumb out |
| D4 | P3 | left c3 column and r3; right c1 r1, thumb in |
| D6 | P4 | left c4 column and r3; right c1 r2, c2 r1 |
| D5 | P5 | left c5 column, thumb out; right c2 r2, c3 r1 |
| D2 | P6 | left thumb in, encoder push; right c2 r3, c3 r2, c4 r1 |
| D1 | P7 | right c3 r3, c4 r2, c5 r1 |
| D7 | INT | wake line from all six array nodes |

All seven drive pins keep an MCU pad. P4 has no array land, but D6 still carries it. The spare pads (D13, D17-D19) and the two encoder A/B pads are untouched.

## 6. Why the array diodes matter

![Sneak paths](assets/07_sneak_paths.svg)

**Legend.** Top path: the real board, 4 diode drops between the driven pin P_a and the sensed pin P_b. Bottom path: one diode per switch, 2 drops. Purple dots are nodes, black arrows are diodes. P_m is the pin of the idle node the leak passes through.


A **sneak path** happens when you press k(a, m) and k(m, b) together and scan (a, b). Current can leak through the idle node m and look like a press of k(a, b).

- **One diode per switch:** the leak crosses 2 diode drops. The sense pin sits at 2.3-2.4 V, which is exactly where a real press lands. The firmware cannot tell them apart, so you get a ghost key.
- **With the node array:** the leak also crosses the charlie diodes, which makes 4 drops. The sense pin only reaches 1.3-1.5 V.

![Voltage ladder](assets/08_voltage_ladder.svg)

**Legend.** Green band: reads HIGH (above 2.31 V). Yellow: undefined (between the thresholds). Blue: reads LOW (below 0.99 V). Each dot is where a path lands. The green and red dots overlap on purpose: a real press and a 2-drop sneak are electrically the same.


At 3.3 V the input thresholds are VIH = 2.31 V (0.7 VDD) and VIL = 0.99 V (0.3 VDD).

- A real press with 2 drops clears VIH by only about 40 mV with 1N4148-class silicon diodes at scan currents.
- A 3-drop sneak lands near 1.8 V, in the undefined band.
- A 4-drop sneak lands at 1.3-1.5 V, well below VIH. This board relies on that gap.

**Diode choice.** Use silicon, 1N4148 class. Schottky diodes raise every sneak level toward VIH and add leakage, which shrinks the gap from both ends.

**Scan polarity matters.** The ladder assumes drive-HIGH, others float. If a pin were ever driven LOW it could sink a node and mid-rail a genuine two-key press. The stock driver reads inputs with pull-downs, matching this assumption.

## 7. State and risks

- **Netlist:** audited. 31 unique (drive, node) pairs, 43 diodes, no K4, no diagonal pairs.
- **Routes:** the left half and the mirror arms R4, R6 and R8 are routed. Mirror arms R1, R2, R3, R5 and R7 need hand-routing in KiCad.
- **ZMK slot count:** zmk.dev says (n-1)(n-2) slots when INT is set, but the code gives n(n-1) = 42. If your pinned release follows the docs, only the encoder push at `RC(5,6)` is affected.
- **Unverified:** the overlay's property names and the pad-to-GPIO constants, because no ZMK checkout is available here.

## 8. Why this design, and is it good practice?

**We did choose the rotated design.** The plain row x column matrix does use fewer diodes (31 versus 43), but it needs 12 pins against 8. The XIAO nRF52840 Plus has 11 usable GPIOs, so it cannot even fit a plain matrix plus the encoder pins. The rotated design is the only one in the table that fits, wakes from sleep, and works on stock ZMK.

**Is it standard practice?** A diode matrix is the conventional choice, and it is the most robust one. A semi-charlieplex is less common. It is acceptable here because:

- ZMK supports it natively, so no custom driver has to be maintained.
- The extra array diodes turn the usual charlieplex ghost problem into a 4-drop path that stays below the input threshold (section 6).
- The pin budget on this MCU leaves no other option.

**What you give up.**

- The noise margin between a real press (about 2.3 V) and a 3-drop sneak is smaller than a plain matrix has. Section 6 shows why the 4-drop version is safe.
- You must use silicon diodes, not Schottky.
- The routing is more complicated. That is why five mirror arms are still ratsnest.
- If a future ZMK release follows the docs' slot count, the encoder push slot changes (section 7).

## 9. Naming: what is convention and what is local

Sources: ZMK kscan docs (zmk.dev/docs/config/kscan), the ZMK `zmk,kscan-gpio-charlieplex` binding, and the QMK "How a Keyboard Matrix Works" page.

| This project | Standard term | Basis |
|---|---|---|
| P1-P7 (drive nets) | **rows** | ZMK charlieplex: "the row is always the driven pin" |
| K1-K7 (node nets) | **columns** | ZMK: "the column always the receiving pin"; `RC(5,0)` is power flowing from the 6th pin in `gpios` to the 1st |
| key diode, P to K | **row2col** | ZMK `diode-direction`: `"row2col"` means diodes point from rows to columns, cathodes on the columns |
| charlie diode K_j to P_j, INT diode K_j to INT | no standard name | specific to this design; ZMK only has the `gpios` list and `interrupt-gpios` |

- **`P` and `K` are not a convention.** Neither ZMK nor QMK uses them. They are names this project's config chose. QMK and ZMK say row and column, and the most common net names in keyboard schematics are `ROW0`/`COL0` style.
- **The letter K is not for "cathode".** The cathodes do sit on the K nets, because the diodes point from P to K, but that is a result of the row2col direction, not the reason for the name.
- **Pin order is the contract.** In ZMK a pin has no name. It is an index into the ordered `gpios` list, and the same index is the row number and the column number. That is why node K_j is sensed on pin P_j, and why the K4 gap cannot be closed by renumbering.
- **Verified against the binding:** `gpios`, `interrupt-gpios`, `wakeup-source`, and the flags (`GPIO_ACTIVE_HIGH` for `gpios`, `GPIO_ACTIVE_HIGH | GPIO_PULL_DOWN` for the interrupt pin) in the overlay match ZMK main. Still unverified: the `&xiao_d` pad constants.
- **Slot count caveat is real in the docs.** The kscan page says n pins give (n-1)(n-2) keys when `interrupt-gpios` is set, and n(n-1) otherwise. The earlier source read gave n(n-1) for main. Check the release you pin.
