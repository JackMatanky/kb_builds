# Jacked Rufous: diode matrix

This guide describes how the 31 switches connect to the XIAO nRF52840 Plus. It
also records why the board uses the rotated semi-charlieplex. The 31 switches
are 30 keys and the encoder push switch.

The guide is the single reference for the matrix. The netlist is in
`ergogen/config.yaml`. The firmware files are in `zmk/`. The figures are in
`assets/`.

## Quick Reference for Agents and Users

- **What is a rotated semi-charlieplex?** Each key connects a drive pin
  (`P1`–`P7`) to a row rail (`R1`–`R6`). Each rail returns to a sense pin
  through a **charlie diode**. This keeps row traces straight (no hop keys)
  while using 7 matrix pins plus 1 wake pin (`INT`).
- **Circuit per key:**
  `Pa (drive pin) -> switch -> key diode (anode on Pa, cathode on Rn) -> Rn (sense node) -> charlie diode -> sense pin`.
- **ZMK mapping:** ZMK treats `P1`–`P7` as `row` (driven) and `R1`–`R6`'s sense
  pins as `col` (receiving), with `diode-direction = "row2col"`.
- **Agent rules when editing `ergogen/config.yaml` or `zmk/`:**
  1. Never pair a drive pin `Pa` with the sense node `Rn` that returns to `Pa`
     (diagonal slots are invalid).
  2. `P4` is drive-only and has no sense node.
  3. Keep `key_diode` polarity `Pa -> Rn` (`row2col`).
  4. Use the Sense Nodes table in Section 2.2 to translate `Rn` to its sense pin
     before computing `RC(row, col)`.

## 1. Summary

The board uses a rotated semi-charlieplex matrix.

- It uses 8 MCU pins: 7 drive pins and 1 wake pin. A plain row and column matrix
  needs 12 pins.
- It uses 43 diodes: 31 key diodes, 6 charlie diodes, and 6 interrupt diodes.
- Every node rail runs straight through its keys. The board has no hop keys.
- It works with the stock ZMK driver `zmk,kscan-gpio-charlieplex`. It needs no
  custom driver.

### Three views of the same 31 keys

![Keyboard colored by sense node](assets/00a_keyboard_r.svg)

![Keyboard colored by drive net](assets/00b_keyboard_p.svg)

![All keys: drive net by sense node](assets/00c_matrix_table.svg)

Each key connects one drive net (P) to one sense node (R). The matrix position
of the key is that pair.

- **First keyboard.** The color is the sense node (R1 to R6). Keys of one color
  form one row of the matrix. The legend under the board shows the pin that each
  node returns to.
- **Second keyboard.** The color is the drive net (P1 to P7). Keys of one color
  have the same MCU pin as the drive pin. Most pins drive keys on both halves.
- **Table.** Each row is a drive net and each column is a sense node. Each cell
  is a key. The cell color is the node. The row marker color is the drive net. A
  grey cell is not possible, because a pin cannot sense its own node. A white
  cell is a free slot.
- **Key names.** `L r2 c3` is the left half, row 2, column 3. `th out` and
  `th in` are the thumb keys. `ENC` is the encoder push switch.
- **Encoder position.** The figures show the encoder at the bottom center for
  clarity. In the board file, the encoder is next to the left thumb cluster. The
  bottom center does not have enough space for the encoder.

## 2. Terms and names

### 2.1 Definitions

| Term                  | Meaning                                                                                              |
| --------------------- | ---------------------------------------------------------------------------------------------------- |
| Drive net (P1 to P7)  | A net from one MCU pin. The firmware sets one drive net HIGH at a time. ZMK calls it a row.          |
| Sense node (R1 to R6) | The net that joins the diode outputs of one row of keys. ZMK calls it a column.                      |
| Sense pin             | The MCU pin that a sense node returns to through its charlie diode.                                  |
| Charlie diode         | The diode from a sense node to its sense pin.                                                        |
| Interrupt diode       | The diode from a sense node to INT. It wakes the MCU.                                                |
| Key diode             | The diode in series with a switch. The anode is on the drive side. The cathode is on the sense node. |
| Slot                  | One drive pin and sense pin pair. `RC(row, col)` is the slot in the ZMK transform.                   |

A key has this circuit: `switch from Pa -> key diode -> Rn`.

### 2.2 Sense nodes

The sense nodes follow the rows. R1 to R3 are the left rows r1 to r3. R4 to R6
are the right rows r1 to r3.

The node number is not the same as the sense pin number.

| Node | Sense pin | Keys on the node                         |
| ---- | --------- | ---------------------------------------- |
| R1   | P6        | left r1                                  |
| R2   | P7        | left r2 and the encoder push             |
| R3   | P1        | left r3 (c2 to c4, thumb out, thumb in)  |
| R4   | P2        | right r1                                 |
| R5   | P3        | right r2                                 |
| R6   | P5        | right r3 (c2 to c4, thumb out, thumb in) |

P4 drives keys, but it does not sense a node. For this reason, the board has 6
nodes and 7 pins.

In the diode array, the order of the nodes is R1, R2, R3, R6, R5, R4. The array
has two groups of three: R1 to R3 on the left, and R6 to R4 on the right. The
right group is the mirror image of the left group (R1 and R4, R2 and R5, R3 and
R6). The thumb nodes R3 and R6 are next to the middle, 11 mm from it. The
encoder is in the gap between the two groups.

Use this table or the grid in section 4 to find the pin for a node. ZMK
identifies a pin only by its index in the `gpios` list.

### 2.3 Naming rules

The names `P` and `R` are local to this project. Neither ZMK nor QMK has a
net-name convention for them.

| This project                      | ZMK and QMK term       | Basis                                                                                         |
| --------------------------------- | ---------------------- | --------------------------------------------------------------------------------------------- |
| P1 to P7                          | row (driven pin)       | ZMK charlieplex: "the row is always the driven pin"                                           |
| R1 to R6                          | column (receiving pin) | ZMK: "the column always the receiving pin". `RC(5,0)` is the 6th pin that drives the 1st pin. |
| Key diode, P to R                 | `row2col`              | ZMK `diode-direction`: the cathodes are on the columns                                        |
| Charlie diode and interrupt diode | no standard name       | They are specific to this design                                                              |

Key positions use `c#` and `r#`. These names are physical. They are not
electrical.

### 2.4 Why these names

The names `D` and `S` did not work:

- `D` is the name of the XIAO pad (`D0` to `D7`). The config already uses these
  pad names as keys. With `D`, the line `D4: P3` becomes `D4: D3`.
- `S` is the reference name of the switches (`S1` to `S30`).

The example `soymilkyway.yaml` uses `P#` for the pin side and `D#` for the diode
node. This project uses `P#` for the pin side too. The `D#` node name has the
same `D` problem in this config, so the nodes use `R#`, named after the rows.
`R` is also the KiCad prefix of resistors, but net names and references are
separate. The names `P` and `R` do not conflict with other net names.

Sources for the naming:

- The ZMK kscan docs (zmk.dev/docs/config/kscan).
- The ZMK `zmk,kscan-gpio-charlieplex` binding.
- The QMK page "How a Keyboard Matrix Works".
- The `soymilkyway.yaml` example in `refs/examples`.

### 2.5 Route entry names

Route entries follow one grammar in all three configs.

| Part   | Meaning                                                       | Examples                                      |
| ------ | ------------------------------------------------------------- | --------------------------------------------- |
| family | What the chain carries                                        | `key_from`, `key_to`, `key_column`, `key_row` |
| side   | Board side. Drive and sense chains only                       | `left`, `right`                               |
| span   | Columns and rows the chain touches                            | `c1_c5_r1_r3`                                 |
| role   | `exit` starts a chain, `link` joins it, `drop` ends at a node | `exit`, `link`, `drop`                        |
| suffix | Fixed ending                                                  | `_route`                                      |

Node buses use `key_bus_rN_drop_route`. Diode routes use `diode_colrow_route`,
`diode_via_route`, and the `array_*` family.

Anchors stay on the first entry of each chain.

| Anchor         | First entry                                                    |
| -------------- | -------------------------------------------------------------- |
| `&power_route` | `power_pos_route`                                              |
| `&reset_route` | `reset_rst_route`                                              |
| `&bat_route`   | `bat_pos_route`                                                |
| `&diode_route` | `diode_colrow_route` (rufous), `diode_f_row_route` (berryline) |

## 3. How the circuit works

### 3.1 One scan step

![Scan principle](assets/02_scan_principle.svg)

The red box is the pin that is driven HIGH. The green box is the sense pin. The
black arrows are diodes. The purple dot is the sense node. The purple box and
dashed line are the wake path. The figure shows one key. The real board has 6
nodes.

1. One drive pin, P_a, goes HIGH. All other pins are floating inputs with a
   pull-down. The firmware never drives a pin LOW.
2. A pressed key on node R_n passes current through its key diode to that node.
3. The charlie diode of the node lifts its sense pin. The MCU reads that pin as
   HIGH while P_a is driven. The MCU then reports `RC(a, sense pin)`.
4. The interrupt diode of the node also lifts INT. While the MCU sleeps, all
   pins stay HIGH and INT has a level interrupt. Any key press wakes the MCU.

The sense pins are R1 to P6, R2 to P7, R3 to P1, R4 to P2, R5 to P3, and R6 to
P5.

The same 7 pins are the driven rows and the sensed columns. A key cannot pair a
pin with its own node. The diagonal is empty, and 7 pins give 7 x 6 = 42 slots.
The board uses 31 slots.

### 3.2 Sneak paths

![Sneak paths](assets/07_sneak_paths.svg)

A sneak path occurs when two keys, k(a,m) and k(m,b), are pressed together. The
scan of the pair (a,b) then shows a false key. Current leaks through the idle
node m.

- **One diode for each switch.** The leak crosses 2 diode drops. The sense pin
  reads 2.3 V to 2.4 V. A real press gives the same value. The firmware cannot
  tell them apart, and a ghost key occurs.
- **With the node array.** The leak also crosses the charlie diodes, for a total
  of 4 diode drops. The sense pin reads only 1.3 V to 1.5 V.

In the top path of the figure, the 4 diode drops are the real board. The bottom
path has one diode for each switch (2 drops).

### 3.3 Voltage levels

![Voltage ladder](assets/08_voltage_ladder.svg)

At 3.3 V, the input thresholds are VIH = 2.31 V (0.7 VDD) and VIL = 0.99 V (0.3
VDD).

| Case                      | Voltage at the sense pin | Result                                                                 |
| ------------------------- | ------------------------ | ---------------------------------------------------------------------- |
| Real press (2 drops)      | 2.25 V (model)           | Reads HIGH only if the threshold is below this value (see section 6.3) |
| 2-drop sneak              | 2.2 V to 2.4 V           | The same as a real press: a ghost key                                  |
| 3-drop sneak              | about 1.8 V              | In the undefined band                                                  |
| 4-drop sneak (this board) | up to 1.33 V (model)     | Reads LOW only if the threshold is above this value (see section 6.3)  |

The board depends on the gap between a real press and a 4-drop sneak.

Two rules protect this gap:

- Use silicon diodes of the 1N4148 class. Schottky diodes raise every sneak
  level toward VIH and add leakage. The gap then gets smaller at both ends.
- Keep the scan polarity: drive HIGH, and let the other pins float. A pin that
  is driven LOW can pull a node down. This can give a mid-rail level for a real
  two-key press. The stock driver reads its inputs with pull-downs, which
  matches this rule.

## 4. Matrix and pin map

### 4.1 Matrix grid

![7x7 matrix grid](assets/05_matrix_grid.svg)

The grid is the ZMK `RC(row, col)` map. The row is the pin that is driven. The
column is the pin that receives. The second header line shows the node that
returns to that pin. Each used cell shows the key name and its logical position
(0 to 30) in the ZMK keymap. The cell color is the node. A grey cell is the
diagonal, and a white cell is a free slot.

- The P4 column is empty. P4 is not a sense pin. This is the result of the
  rotation.
- 11 slots are free (42 - 31).
- The ZMK kscan page gives (n-1)(n-2) slots with `interrupt-gpios`. In that
  formula, n counts the INT pin. Here n = 8, so the result is 42. The driver
  loops over all 7 x 6 pairs.
- The encoder push is on R2. It is driven from P6 in slot `RC(5,6)`.
- The grid is the 49-cell `zmk,matrix-transform` in the overlay, cell for cell.

This grid is the one place where the node numbers and pin numbers differ. Use it
when you write the keymap.

### 4.2 MCU pin map

![MCU pin map](assets/06_pin_map.svg)

The blue lines connect an MCU pad (left) to the drive net it carries (right).
The purple line is the wake net.

| Pad | Net | Keys it drives                                         |
| --- | --- | ------------------------------------------------------ |
| D2  | P1  | left c1 column; right c4 r3, c5 r2                     |
| D5  | P2  | left c2 column and r3; right thumb out                 |
| D4  | P3  | left c3 column and r3; right c1 r1, thumb in           |
| D6  | P4  | left c4 column and r3; right c1 r2, c2 r1              |
| D3  | P5  | left c5 column, thumb out; right c2 r2, c3 r1          |
| D0  | P6  | left thumb in, encoder push; right c2 r3, c3 r2, c4 r1 |
| D1  | P7  | right c3 r3, c4 r2, c5 r1                              |
| D7  | INT | wake line from the 6 sense nodes (R1 to R6)            |

All 7 drive pins keep an MCU pad. P4 has no node, but pad D6 still carries it.

**Pin budget.** The XIAO nRF52840 Plus has 11 GPIOs. The 7 drive pins, INT, and
the 2 encoder channels (A and B) use 10 of them. One GPIO is free. The spare
pads are D13 and D17 to D19.

### 4.3 Diode array declaration

The `diode_array` zone in `ergogen/config.yaml` uses a rows-by-columns
declaration.

- Rows are the sense nodes. `r1` maps R1 with mirror R4. `r2` maps R2 with
  mirror R5. `r3` maps R3 with mirror R6.
- Columns are `cp` (charlie diode) and `int` (interrupt diode).
- Point names are `diode_array_cp_r1` to `diode_array_cp_r3` and
  `diode_array_int_r1` to `diode_array_int_r3`. Mirrored points get a `mirror_`
  prefix.
- The `int` column sits outside `cp`. Its shift `[0, -2.6]` sits on `r1`, and
  `r2` and `r3` inherit it.

The zone anchor rotates -90 degrees. `adjust.rotate: 90` returns every point to
rotation 0. Route strings stay in board coordinates.

## 5. Design record

### 5.1 Options compared

![Design comparison: diodes for each design](assets/01_comparison.svg)

The bars show the diode count. The caption under each name shows the pin count.
Green is the chosen design, orange is the alternative on file, and grey is the
rest. Fewer pins usually need more diodes. Neither value alone ranks the
designs.

| Design                       | Pins    | Diodes   | Sneak path                 | Wake             | Stock ZMK | Verdict             |
| ---------------------------- | ------- | -------- | -------------------------- | ---------------- | --------- | ------------------- |
| Plain row x column           | 12      | 31       | 2 drops                    | any pin          | yes       | most pins           |
| Semi-charlieplex as built    | 7 + INT | 45       | 4 drops (array)            | INT rail         | yes       | baseline            |
| **Rotated semi-charlieplex** | 7 + INT | **43**   | 4 drops (array)            | INT rail         | yes       | **chosen**          |
| Improved square + dual wake  | 10      | 44       | 3 to 4 drops               | INT bus          | yes       | alternative on file |
| JDM + choke diodes           | 8       | about 35 | choked by an extra diode   | none (must poll) | no        | rejected            |
| Round-robin                  | 7       | 31       | needs 1.3 V for each diode | constant scan    | yes       | rejected            |

### 5.2 Why the rotated design

The plain matrix has fewer diodes (31 and not 43). It also needs 12 pins and not 8. The XIAO has 11 GPIOs, so a plain matrix does not fit with the encoder pins.
The rotated design is the only design in the table that fits, wakes from sleep,
and works with stock ZMK.

A diode matrix is the conventional and most robust choice. A semi-charlieplex is
less common. It is acceptable here for these reasons:

- ZMK supports it. No custom driver is necessary.
- The array diodes make a sneak path of 4 diode drops. This stays below the
  input threshold (section 3.3).
- The pin budget of this MCU leaves no other option.

The design has these costs:

- The voltage margin of a real press is small (section 6.3).
- You must use silicon diodes.
- The routing is more complex. Five mirror chains (P3 to P7) are not yet routed
  (section 6.2).

### 5.3 As built and rotated

![As-built board traces](assets/03_board_as_built.svg)

This figure uses the previous names. `K1` to `K7` are the 7 old sense nodes. The
drive pins are `P1` to `P7`. Each colored line is one node rail. The green
dashed lines are the 4 hop keys. They all land on the old K4 pad.

In the as-built board, a key cannot use the drive pin of its own node. Four keys
had no free pin on their node. These keys are the left c2 r3, the right c2 r1,
the right c3 r2, and the right thumb-in. The design moved each of them to the K4
node. Each hop key then needed a trace across the bridge to the K4 pad.

![Rotated board traces](assets/04_board_rotated.svg)

This figure uses the current names (R1 to R6). The hop keys are gone, and every
label matches its rail color. The labels changed on the right half, on the left
r3 keys, and on both thumb clusters.

The rotation rule:

> No key uses the sense pin of its own node.

The old K4 then has no keys. The design removes the K4 array column (the charlie
diode and the interrupt diode). The 6 remaining nodes are R1 to R6.

Net P1 now has two islands: the left c1 column, and the right c4 r3 and c5 r2
keys. The MCU joins them. The dotted grey lines in the figure show this.

|               | As built | Rotated |
| ------------- | -------- | ------- |
| Array columns | 7        | 6       |
| Array diodes  | 14       | 12      |
| Total diodes  | 45       | 43      |
| Hop keys      | 4        | 0       |
| Drive pins    | 7 + INT  | 7 + INT |

The pin count does not change. The rotation removes diodes and trace detours. It
does not remove MCU pins.

### 5.4 Alternative: improved square matrix

The improved square matrix (kbd.news 1415) with dual wake (kbd.news 1810) is the
same diode network as the rotated design on this board. The design moves each
isolation diode to the other end of its rail.

|                | Rotated semi-charlieplex (chosen)      | Improved square                 |
| -------------- | -------------------------------------- | ------------------------------- |
| Diode count    | 31 key + 6 charlie + 6 INT = 43        | 31 key + 7 segment + 6 IRQ = 44 |
| Genuine press  | key + charlie = 2 drops                | segment + key = 2 drops         |
| Sneak path     | 4 drops, 1.3 V to 1.5 V at the far pin | 4 drops, the same level         |
| Pins and slots | 10 pins, 42 slots                      | the same                        |
| Firmware       | stock charlieplex driver               | stock driver, the same slot map |

The improved square gives no benefit here. It has the same pins and margins, and
one more diode. It stays on file as a fallback.

If the rotated design has a margin problem in a measurement, do these steps:

1. Move the 6 isolation diodes to the pin ends of the 7 column rails. These are
   the segment diodes. The direction is sense to pin.
2. Add the sixth IRQ diode.
3. Connect the sense rails directly to the pins.

The firmware and slot map do not change. Before you order parts, check that the
segment direction in the kbd.news 1415 article matches this derivation. The
reverse direction blocks sneak paths earlier and breaks nothing.

### 5.5 Wake options

- **pete-dual wake (ZMK PR 1694).** All 7 pins idle HIGH, and INT has a level
  interrupt. A key press feeds INT through the key and its IRQ diode. This board
  already does this.
- **wolfwood wake (kbd.news 1810, original).** One extra wake-feed pin drives
  all 7 drive rails through 7 diodes. The scan pins sleep as low inputs with
  edge interrupts on each pin. It needs 7 extra diodes and a custom driver,
  because the stock driver idles the pins HIGH. This design is rejected. The
  wolfwood variant has 45 diodes and 1 extra pin.

An older figure of 38 diodes for the square variant counted the scan diodes
only.

### 5.6 Rejected designs

- **JDM + choke diodes** (kbd.news 1391 and 2906): it needs about 35 diodes, and
  it has no wake function. The MCU must poll.
- **Round-robin** (kbd.news 1400): it needs 1.25 V to 1.3 V for each diode. No
  diode gives this at 3.3 V on a battery.

Sources for the comparison: kbd.news 1391, 1400, 1415, 1810 and 2906, ZMK PR
1694, and the `soymilkyway.yaml` and chuck `config.yaml` examples.

## 6. Status, risks, and open items

This section records uncertain facts. The sentences are not in strict STE,
because the uncertainty is the content.

### 6.1 Verified

- **Netlist.** An audit found 31 unique (drive, node) pairs, 43 diodes, and no
  diagonal pairs. This audit ran before the names changed to P1 to P7 and R1 to
  R6. After the rename and the array reorder, a hand check compared all 31 keys
  against the overlay `RC()` map. The connections did not change.
- **Driver behavior.** The source file `kscan_gpio_charlieplex.c` (ZMK main)
  shows these facts. All pins are inputs. One pin is driven HIGH. Nothing is
  driven LOW. The inputs read with pull-downs. With INT set, the idle state is
  all pins HIGH with a level interrupt on INT.
- **Overlay properties.** `gpios`, `interrupt-gpios`, `wakeup-source`, and the
  GPIO flags in the overlay match ZMK main.

### 6.2 Open items

- **Routes.** The mirror chains for P3 to P7 need hand-routing in KiCad. The six
  node bus routes (`key_bus_r1_drop_route` to `key_bus_r6_drop_route`) still end
  at the old array column positions. Capture them again in KiCad after the array
  reorder.
- **INT trace.** The MCU is front-only and not reversible. The INT bus on the
  back copper does not reach MCU pad 8. Route this connection by hand.
- **Pad constants.** The `&xiao_d` pad-to-GPIO constants in the overlay are not
  verified. No ZMK checkout was available.
- **Encoder position.** The encoder does not fit at the bottom center. The space
  is about 9 mm high at the center line, and the encoder needs 15 mm. The cause
  is the diode array and the notch edge. Options: move the diode array, lower
  the bottom edge, or use the free spot at about x = 229 mm. This item needs a
  decision.

### 6.3 Voltage risk (not verified)

The board is outside the nRF52840 guaranteed input limits. It works only if the
real input threshold is in a narrow range.

The datasheet limits are VIH min = 0.7 VDD (2.31 V) and VIL max = 0.3 VDD (0.99
V). A real press crosses 2 diodes. A ghost press crosses 4 diodes. No diode can
meet both limits. Each diode must drop at most 0.50 V for a real press and at
least 0.58 V for a ghost.

A circuit model of the 31-key netlist gives these values. The model uses SPICE
1N4148 parameters, 3.3 V, and 13 kOhm internal pull-downs. No hardware
measurement supports them.

| Case                    | Sense pin voltage | Datasheet limit |
| ----------------------- | ----------------- | --------------- |
| Real press, worst key   | 2.25 V (0.68 VDD) | VIH min 2.31 V  |
| Ghost press, worst case | 1.33 V (0.40 VDD) | VIL max 0.99 V  |

The board works if the real threshold is between 1.33 V and 2.25 V (0.40 to 0.68
VDD). A threshold near 0.5 VDD is in this range. Nordic states that the
threshold varies between chips and between pins. A warm board lowers the diode
drops. This moves both voltages up, and the ghost voltage can approach the
threshold.

The diode drop is about 0.5 V at the pull-down current (about 100 to 200 uA). It
is not the 0.7 V of the datasheet, which is for 10 mA.

Ghost presses cannot be avoided by key placement. The netlist has 92
combinations of two held keys that make a third key appear. 63 of them use one
key on each hand. A better placement of the drive pins reduces the number to 85
at best.

### 6.4 Failure modes

Firmware cannot fix either mode. ZMK has no ghost filter, and debounce does not
help.

| Symptom                                                                  | Cause                                                | Rework                                                                          |
| ------------------------------------------------------------------------ | ---------------------------------------------------- | ------------------------------------------------------------------------------- |
| A third key appears while two keys are held (often one key on each hand) | The threshold is too low for the ghost voltage       | Add a 4.7 kOhm resistor from each of P1 to P7 to GND. This is not on the board. |
| Keys do not register                                                     | The threshold is too high for the real press voltage | Replace the diodes with a lower-Vf part                                         |

Check the board in this order when it exists:

1. Hold a key on P7 to P3 and a key on P3 to P5. The key on P7 to P5 must not
   appear. This is the worst ghost case.
2. Type normal chords, for example Shift and a letter.
3. If the board fails and neither rework helps, the matrix does not work with
   this MCU. A plain matrix needs 12 pins for 31 keys, and the board has 11.

## 7. Notes for maintainers

- The figures in `assets/` are static SVG files. They are not generated from
  `config.yaml`. If the netlist changes, update the figures by hand.
- Figure 03 uses the previous names (`K1` to `K7`). All other figures use `P`
  and `R`.
- `config.yaml` uses the same names: `P1` to `P7` for the pins and `R1` to `R6`
  for the sense nodes.
- The nodes were renamed from `K1` to `K7` to `R1` to `R6`, in row order. The
  old and new names are:

| Old node | New node  |
| -------- | --------- |
| K1       | R3        |
| K2       | R4        |
| K3       | R5        |
| K4       | (removed) |
| K5       | R6        |
| K6       | R1        |
| K7       | R2        |
