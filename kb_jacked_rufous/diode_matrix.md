# Jacked Rufous: diode matrix

This guide explains how the 31 switches (30 keys plus the encoder push) reach the XIAO nRF52840 Plus, and why the board uses the **rotated semi-charlieplex**. The figures only show structure and labels. The reasoning is in the text.

The netlist lives in `ergogen/config.yaml`. The firmware side is `zmk/jacked_rufous.overlay`.

![Keyboard coloured by sense node (SN)](assets/00a_keyboard_sn.svg)

![Keyboard coloured by drive net (DR)](assets/00b_keyboard_dr.svg)

![All keys: drive net by sense node](assets/00c_matrix_table.svg)

**Three views of the same 31 keys.** Each key connects one drive net (DR) to one sense node (SN), and the matrix position is that pair.

- **First keyboard: sense nodes.** Colour is the sense node, SN1 to SN6. Keys of one colour are one row of the matrix: left r3 is SN1, right r1 is SN2, right r2 is SN3, right r3 is SN4, left r1 is SN5 and left r2 plus the encoder is SN6. The legend under the board gives the pin each node returns to.
- **Second keyboard: drive nets.** Colour is the drive net, DR1 to DR7. Keys of one colour are driven from the same MCU pin. The drive nets cut across the board: most pins drive keys on both halves.
- **Table.** Rows are the drive nets, columns are the sense nodes, and each cell is a key. The cell colour is the node (same as the first keyboard) and the row marker is the drive colour (same as the second keyboard). Grey cells are impossible (a pin cannot sense itself), and white cells are free slots.
- **Key names.** `L r2 c3` is the left half, row 2, column 3. `th out` and `th in` are the thumb keys. `ENC` is the encoder push.
- **Encoder position.** The encoder is drawn at the bottom centre of the board for readability. It is not taken from the board file, where the encoder sits beside the left thumb cluster.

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

**Legend.** Red box: the pin being driven HIGH. Green box: the pin that senses. Black arrows: diodes (current flows the way they point). Purple dot: the shared sense node of one row of keys. Purple box and dashed line: the wake path. The diagram shows one key; the real board repeats it for each of the six nodes.

1. **Drive.** One pin, DR_a, goes HIGH. Every other pin is a floating input with a pull-down. Nothing is ever driven LOW.
2. **Press.** A pressed key on node SN_n passes current through its own diode onto that node.
3. **Sense.** The node's charlie diode lifts its sense pin (SN1 to DR1, SN2 to DR2, SN3 to DR3, SN4 to DR5, SN5 to DR6, SN6 to DR7). The MCU sees that pin high while DR_a was driven and reports `RC(a, sense pin)`.
4. **Wake.** The interrupt diode from the node to INT also goes high. While the MCU sleeps, all pins sit HIGH with a level interrupt on INT, so any press wakes it.

**Where the pin saving comes from.** A plain matrix has separate row and column pins. Here the same 7 pins are both the driven rows and the sensed columns. A key cannot pair a pin with its own node, so the diagonal is empty and 7 pins give 7 x 6 = 42 slots. This board uses 31 of them.

## 3. As built vs rotated

![As-built board traces](assets/03_board_as_built.svg)

**Legend.** The as-built figure uses the previous names: `K1`-`K7` are the old seven sense nodes and the drive pins are `DR1`-`DR7`. Each coloured line is one node rail. Green dashed boxes and lines are the four hop keys, all landing on the old K4 pad. The small boxes at the bottom are the array pads, plus the INT line from the MCU.

In the as-built board, every key on a node had to use a drive pin other than that node's own pin. Four keys had no free pin left on their node: the left c2 r3 key, the right c2 r1 key, the right c3 r2 key and the right thumb-in key. Each one was moved to the K4 node, and each of those "hop" keys dragged a trace across the bridge to the K4 array pad.

![Rotated board traces](assets/04_board_rotated.svg)

**What changed.** The green dashed boxes are gone, so every label matches its rail colour. Labels changed on the right half, on the left r3 keys and on both thumb clusters. The thin dotted grey lines join the two DR1 islands. This figure uses the current names (SN1-SN6).

The fix is a rotation rule: **a row on a node drives from the pins that come after that node's own pin.** That shifts the right-half rows and the left r3 and thumb rows. The old K4 then has no keys, so its array column (the charlie diode and the interrupt diode) is deleted, not left idle. The six remaining nodes are renumbered SN1-SN6.

One side effect: net DR1 now has two islands (the left c1 column, and the right c4 r3 and c5 r2 keys). They are joined at the MCU, so nothing is disconnected.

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

**Legend.** The columns are the MCU pin that receives (DR1-DR7), and the second header line shows which node returns to that pin (SN1-SN6). DR4 receives nothing because it is not a sense pin. Coloured cells are used slots, coloured by node like the first keyboard. Each shows the key name and its logical position (0-30) in the ZMK keymap. Grey cells are the diagonal and white cells are free.

Read the grid as `RC(row, col)`: the row is the pin being driven, the column is the pin that receives it. Colour shows the node.

- The grey diagonal is impossible by construction.
- The DR4 column is empty because DR4 has no node. This is what the rotation produces.
- 11 off-diagonal slots are free (42 - 31).
- The encoder push is on SN6 and is driven from DR6, slot `RC(5,6)`.

This grid is the 49-cell `zmk,matrix-transform` in the overlay, cell for cell. It is the only place where node numbers and pin numbers differ, so use it when you write the keymap.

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
| D7 | INT | wake line from all six array nodes (SN1-SN6) |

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

- **Netlist:** audited before the SN renumbering (31 unique (drive, node) pairs, 43 diodes, no diagonal pairs). After renumbering, the built PCB is identical to the previous one once the SN names are mapped back, so nothing electrical changed.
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

**Nets in this project:** `DR1`-`DR7` are the drive nets (MCU pin side, "rows" in ZMK terms) and `SN1`-`SN6` are the sense nodes ("columns" in ZMK terms). A key reads `switch from DRa -> diode -> SNn`. Each node returns to one MCU pin through its charlie diode. ZMK identifies a pin only by its index in the `gpios` list, so the receiving column index is the pin number, not the node number.

| Node | Charlie diode returns to | Keys on the node |
|---|---|---|
| SN1 | DR1 | left r3 (c2-c4, thumb out, thumb in) |
| SN2 | DR2 | right r1 |
| SN3 | DR3 | right r2 |
| SN4 | DR5 | right r3 (c2-c4, thumb out, thumb in) |
| SN5 | DR6 | left r1 |
| SN6 | DR7 | left r2 and the encoder push |

DR4 drives keys but senses nothing, so there are six nodes (SN1-SN6) on seven pins. The nodes are numbered 1-6 in order; the receiving pin for SN4, SN5 and SN6 is DR5, DR6 and DR7.

| This project | ZMK / QMK term | Basis |
|---|---|---|
| DR1-DR7 | row (driven pin) | ZMK charlieplex: "the row is always the driven pin" |
| SN1-SN6 | column (receiving pin) | ZMK: "the column always the receiving pin"; `RC(5,0)` is the 6th pin driving the 1st |
| key diode DR to SN | `row2col` | ZMK `diode-direction`: cathodes on the columns |
| charlie diode SNn to its sense pin, INT diode SNn to INT | no standard name | specific to this design |

**Why these names.** Neither ZMK nor QMK has a one-letter net convention; they say row and column. The earlier names `P`/`K` were not from any source. The example `soymilkyway.yaml` uses `P#` for the pin side and `D#` for the diode node, with the charlie diode `D# -> P#`, which is the same structure as this board.

I tried `D`/`S` first and rejected it. `D` collides with the XIAO pad names `D0`-`D7`, which this config already uses as keys (`D4: DR3` would have read `D4: D3`, and the overlay mapping would have read "D1 = D0"). `S` collides with the switch references `S1`-`S30`. The soymilkyway `D`/`P` pair has the same `D` clash here, because that example names nets after the MCU pads directly and this config does not. `DR`/`SN` clash with nothing.

**Numbering.** The sense nodes are numbered 1-6 in order, as requested. This breaks the old rule that node number equals sense pin. Use the node table above or the grid in section 4 whenever you need the pin: SN4, SN5 and SN6 sense on DR5, DR6 and DR7.

Other points:
- Key positions keep `c#`/`r#`, which are physical, not electrical.
- **Verified against the binding:** `gpios`, `interrupt-gpios`, `wakeup-source` and the flags in the overlay match ZMK main. The `&xiao_d` pad constants are still unverified.
- **Slot count:** the kscan page says n pins give (n-1)(n-2) keys when `interrupt-gpios` is set. Main's source gave n(n-1) in the earlier read. Check the release you pin.

## 10. Alternatives on file, pin budget and open measurements

This section keeps what was in the old review drawings (`diode_options.svg`, `improved_square.svg`, `charlieplex_rotated.svg`) that the sections above do not cover.

**Pin budget (XIAO nRF52840 Plus, 11 GPIOs).** 7 drive pins (DR1-DR7), 1 wake pin (INT) and 2 encoder channels (A, B) use 10. One GPIO is left over. The spare pads on the footprint are D13 and D17-D19.

**Improved square matrix (kbd.news 1415) with dual wake (1810).** On this board it is the same diode network as the rotated semi-charlieplex, with each isolation diode moved from one end of its rail to the other:

| | Rotated semi-charlieplex (chosen) | Improved square |
|---|---|---|
| Diode count | 31 key + 6 charlie + 6 INT = 43 | 31 key + 7 segment + 6 IRQ = 44 |
| Genuine press | key + charlie = 2 drops | segment + key = 2 drops |
| Sneak path | 4 drops, 1.3-1.5 V at the far pin | 4 drops, same residue |
| Pins and slots | 10 pins, 42 slots | same |
| Firmware | stock charlieplex driver | stock charlieplex driver, same slot map |

It buys nothing here: same pins, same margins, one more diode. It stays on file as a fallback. If the rotated design ever shows margin trouble in measurement, mirror the six isolation diodes to the pin ends of the seven column rails (segment diodes, sense-to-pin direction), add the sixth IRQ diode, and land the sense rails directly on the pins. The firmware and slot map stay identical. Before ordering parts, check that the segment direction in the 1415 article matches this derivation. The reverse direction blocks sneaks even earlier and breaks nothing.

**Wake options.**
- **pete-dual wake (ZMK PR 1694):** idle with all seven pins HIGH and a level interrupt on INT. A press feeds INT through the key and its IRQ diode. This design already does this, so nothing is added.
- **wolfwood wake (1810 original):** one extra wake-feed pin drives all seven drive rails through seven diodes, and the scan pins sleep as low inputs with per-pin edge interrupts. It costs 7 extra diodes and a custom driver, because the stock driver idles pins HIGH. Rejected for this board.
- **Earlier counts:** an earlier 38-diode figure for the square variant was scan-only, and the wolfwood variant totals 45 diodes plus 1 pin.

**Rejected designs, with the reason.** The JDM and choke-diode design (kbd.news 1391, 2906) needs about 35 diodes and gives no wake, so it must poll. The round-robin design (1400) needs 1.25-1.3 V per diode, which no diode gives at 3.3 V on battery. Sources for the comparison: kbd.news 1391, 1400, 1415, 1810 and 2906, ZMK PR 1694, and the `soymilkyway.yaml` and chuck `config.yaml` examples.

**Driver behaviour confirmed in the source** (`kscan_gpio_charlieplex.c`, ZMK main): all pins are inputs and one pin is driven HIGH, nothing is ever driven LOW, inputs read with pull-downs, and with INT set the idle state is all pins HIGH with a level interrupt on INT.

**Open measurement.** A genuine press lands at 2.2-2.4 V and the input threshold is 2.31 V, so the margin may be close to zero. This number is not yet backed by hardware. Measure one prototype chain press (the kbd.news 1391 method) before a parts order. It is the one claim in this guide that both designs depend on.

