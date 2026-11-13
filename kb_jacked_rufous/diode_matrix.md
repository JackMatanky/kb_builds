# Jacked Rufous: diode matrix

This guide explains how the 31 switches (30 keys plus the encoder push) reach the XIAO nRF52840 Plus, and why the board uses the **rotated semi-charlieplex**. The figures only show structure and labels. The reasoning is in the text.

The netlist lives in `ergogen/config.yaml`. The firmware side is `zmk/jacked_rufous.overlay`.

![Keyboard overview: every key coloured by its node](assets/00_overview.svg)

**Top: the keys on the board. Bottom: the same keys in the matrix.** Each key has the same colour in both halves of the picture, and the colour is the sense node it connects to: SN1 red, SN7 purple, SN6 blue on the left; SN2 orange, SN3 yellow, SN5 teal on the right.

- **Key label.** `DR3-SN6` means the key is driven from DR3 and read on SN6. The small text is the key's physical position, so `c3 r1` is column 3, row 1.
- **Matrix grid.** Rows are the drive nets DR1-DR7 and columns are the sense nodes SN1-SN7. A coloured cell is a key. Grey cells are the diagonal (a pin cannot sense itself). White cells are free slots. SN4 is empty on purpose.
- **Reading across.** Keys of one colour share a node, so a column of the grid is a group of keys on the board. Find a key on the board, then find its name in the grid to see which pin drives it.
- **Encoder.** The rotary encoder's push switch is drawn at the bottom centre of the board. It sits on SN7 and is driven from DR6, which is the grid cell at DR6 and SN7.
- **Drawing note.** The encoder position here is a schematic choice for readability. It is not taken from the board file, where the encoder is placed beside the left thumb cluster.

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

**Legend.** Red box: the pin being driven HIGH. Green box: the pin being sensed. Black arrows: diodes (current flows the way they point). Purple dot: the shared node SN_j for one row of keys. Purple box and dashed line: the wake path. The diagram shows one key; the real board repeats it for each of the six array nodes.


1. **Drive.** One pin, DR_a, goes HIGH. Every other pin is a floating input with a pull-down. Nothing is ever driven LOW.
2. **Press.** A pressed key k(a, j) passes current through its own diode onto the shared node SN_j.
3. **Sense.** The charlie diode from SN_j to DR_j lifts pin DR_j. The MCU sees DR_j high while DR_a was driven, and reports the slot `RC(a, j)`.
4. **Wake.** The interrupt diode from SN_j to INT also goes high. While the MCU sleeps, all pins sit HIGH with a level interrupt on INT, so any press wakes it.

**Where the pin saving comes from.** A plain matrix has separate row and column pins. Here the same 7 pins are both the driven rows and the sensed columns (one column per node). A key (a, j) cannot exist when a = j, so the diagonal is empty and 7 pins give 7 x 6 = 42 slots. This board uses 31 of them.

## 3. As built vs rotated

![As-built board traces](assets/03_board_as_built.svg)

**Legend.** Each coloured line is one node rail: SN6 blue, SN7 purple, SN1 red on the left; SN2 orange, SN3 yellow, SN5 teal on the right. Labels read `drive net - node net` (for example `DR2-SN6`). Green dashed boxes and lines are the four hop keys, all landing on the SN4 pad. The small boxes at the bottom are the array pads, SN1 to SN7, plus the INT line from the MCU.


In the as-built board, every key on node SN_j must use a drive pin other than DR_j. Four keys had no free pin left on their node: the left c2 r3 key, the right c2 r1 key, the right c3 r2 key and the right thumb-in key. Each one was moved to the SN4 node, and each of those "hop" keys dragged a trace across the bridge to the SN4 array pad. These are the green dashed lines in the figure.

![Rotated board traces](assets/04_board_rotated.svg)

**What changed from the previous figure.** The green dashed boxes are gone, so every label now matches its own rail colour. There is no SN4 pad at all. Labels changed on the right half (`DR3-SN2` instead of `DR1-SN2`, and so on), on the left r3 keys (`DR2-SN1`, `DR3-SN1`, `DR4-SN1`) and on both thumb clusters. The thin dotted grey lines join the two DR1 islands.


The fix is a rotation rule: **a row on node SN_j drives from the pins that come after j.** That shifts the right-half rows and the left r3 and thumb rows by one or more pins. SN4 then has no keys, so its array column (the charlie diode and the interrupt diode) is deleted, not left idle, and every rail ends at its own array pad.

One side effect: net DR1 now has two islands (the left c1 column, and the right c4 r3 and c5 r2 keys). They are joined at the MCU, so nothing is disconnected, but it shows as a dashed link in the figure.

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

**Legend.** Coloured cells are used slots. Each shows the key name and its logical position number (0-30) in the ZMK keymap. Grey is the diagonal, and white is a free slot. The SN4 column is white throughout because no key uses that node.


Read the grid as `RC(row, col)`: the row is the pin being driven, the column is the node that receives it. Colour shows the node.

- The grey diagonal is impossible by construction.
- The SN4 column is empty, which is the whole point of the rotation. It is shown only to keep the 7x7 shape of the transform; there is no SN4 diode or pad on the board.
- 11 off-diagonal slots are free (42 - 31).
- The encoder push shares node SN7 with the left r2 keys and is driven from DR6, slot `RC(5,6)`.

This grid is the 49-cell `zmk,matrix-transform` in the overlay, cell for cell.

## 5. MCU pin map

![MCU pin map](assets/06_pin_map.svg)

**Legend.** Blue lines link an MCU pad (left) to the drive net it carries (right). The purple line is the wake net.


| Pad | Net | Drives |
|---|---|---|
| D0 | DR1 | left c1 column; right c4 r3, c5 r2 |
| D3 | DR2 | left c2 column and r3; right thumb out |
| D4 | DR3 | left c3 column and r3; right c1 r1, thumb in |
| D6 | DR4 | left c4 column and r3; right c1 r2, c2 r1 |
| D5 | DR5 | left c5 column, thumb out; right c2 r2, c3 r1 |
| D2 | DR6 | left thumb in, encoder push; right c2 r3, c3 r2, c4 r1 |
| D1 | DR7 | right c3 r3, c4 r2, c5 r1 |
| D7 | INT | wake line from all six array nodes |

All seven drive pins keep an MCU pad. DR4 has no array land, but D6 still carries it. The spare pads (D13, D17-D19) and the two encoder A/B pads are untouched.

## 6. Why the array diodes matter

![Sneak paths](assets/07_sneak_paths.svg)

**Legend.** Top path: the real board, 4 diode drops between the driven pin DR_a and the sensed pin DR_b. Bottom path: one diode per switch, 2 drops. Purple dots are nodes, black arrows are diodes. DR_m is the pin of the idle node the leak passes through.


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

- **Netlist:** audited. 31 unique (drive, node) pairs, 43 diodes, no SN4, no diagonal pairs.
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

Sources: ZMK kscan docs (zmk.dev/docs/config/kscan), the ZMK `zmk,kscan-gpio-charlieplex` binding, the QMK "How a Keyboard Matrix Works" page, and the `soymilkyway.yaml` example in `refs/examples`.

**Nets in this project:** `DR1`-`DR7` are the drive nets (MCU pin side, "rows" in ZMK terms) and `SN1`-`SN7` are the sense nodes ("columns" in ZMK terms). A key reads `switch from DRa -> diode -> SNj`, and the charlie diode runs `SNj -> DRj`. The number is the pin index, which is the contract in ZMK: the same index in `gpios` is the row number and the column number.

| This project | ZMK / QMK term | Basis |
|---|---|---|
| DR1-DR7 | row (driven pin) | ZMK charlieplex: "the row is always the driven pin" |
| SN1-SN7 | column (receiving pin) | ZMK: "the column always the receiving pin"; `RC(5,0)` is the 6th pin driving the 1st |
| key diode DR to SN | `row2col` | ZMK `diode-direction`: cathodes on the columns |
| charlie diode SNj to DRj, INT diode SNj to INT | no standard name | specific to this design |

**Why these names.** Neither ZMK nor QMK has a one-letter net convention; they say row and column. The earlier names `P`/`K` were not from any source. The example `soymilkyway.yaml` uses `P#` for the pin side and `D#` for the diode node, with the charlie diode `D# -> P#`, which is the same structure as this board.

I tried `D`/`S` first and rejected it. `D` collides with the XIAO pad names `D0`-`D7`, which this config already uses as keys (`D4: DR3` would have read `D4: D3`, and the overlay mapping would have read "D1 = D0"). `S` collides with the switch references `S1`-`S30`. The soymilkyway `D`/`P` pair has the same `D` clash here, because that example names nets after the MCU pads directly and this config does not. `DR`/`SN` clash with nothing.

Other points:
- Key positions keep `c#`/`r#`, which are physical, not electrical.
- **Verified against the binding:** `gpios`, `interrupt-gpios`, `wakeup-source` and the flags in the overlay match ZMK main. The `&xiao_d` pad constants are still unverified.
- **Slot count:** the kscan page says n pins give (n-1)(n-2) keys when `interrupt-gpios` is set. Main's source gave n(n-1) in the earlier read. Check the release you pin.
