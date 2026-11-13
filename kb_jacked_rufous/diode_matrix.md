# Jacked Rufous: diode matrix

This guide describes how the 31 switches connect to the XIAO nRF52840 Plus. It also records why the board uses the rotated semi-charlieplex. The 31 switches are 30 keys and the encoder push switch.

The guide is the single reference for the matrix. The netlist is in `ergogen/config.yaml`. The firmware files are in `zmk/`. The figures are in `assets/`.

## 1. Summary

The board uses a rotated semi-charlieplex matrix.

- It uses 8 MCU pins: 7 drive pins and 1 wake pin. A plain row and column matrix needs 12 pins.
- It uses 43 diodes: 31 key diodes, 6 charlie diodes, and 6 interrupt diodes.
- Every node rail runs straight through its keys. The board has no hop keys.
- It works with the stock ZMK driver `zmk,kscan-gpio-charlieplex`. It needs no custom driver.

### Three views of the same 31 keys

![Keyboard colored by sense node](assets/00a_keyboard_sn.svg)

![Keyboard colored by drive net](assets/00b_keyboard_dr.svg)

![All keys: drive net by sense node](assets/00c_matrix_table.svg)

Each key connects one drive net (DR) to one sense node (SN). The matrix position of the key is that pair.

- **First keyboard.** The color is the sense node (SN1 to SN6). Keys of one color form one row of the matrix. The legend under the board shows the pin that each node returns to.
- **Second keyboard.** The color is the drive net (DR1 to DR7). Keys of one color have the same MCU pin as the drive pin. Most pins drive keys on both halves.
- **Table.** Each row is a drive net and each column is a sense node. Each cell is a key. The cell color is the node. The row marker color is the drive net. A grey cell is not possible, because a pin cannot sense its own node. A white cell is a free slot.
- **Key names.** `L r2 c3` is the left half, row 2, column 3. `th out` and `th in` are the thumb keys. `ENC` is the encoder push switch.
- **Encoder position.** The figures show the encoder at the bottom center for clarity. In the board file, the encoder is next to the left thumb cluster. The bottom center does not have enough space for the encoder.

## 2. Terms and names

### 2.1 Definitions

| Term | Meaning |
|---|---|
| Drive net (DR1 to DR7) | A net from one MCU pin. The firmware sets one drive net HIGH at a time. ZMK calls it a row. |
| Sense node (SN1 to SN6) | The net that joins the diode outputs of one row of keys. ZMK calls it a column. |
| Sense pin | The MCU pin that a sense node returns to through its charlie diode. |
| Charlie diode | The diode from a sense node to its sense pin. |
| Interrupt diode | The diode from a sense node to INT. It wakes the MCU. |
| Key diode | The diode in series with a switch. The anode is on the drive side. The cathode is on the sense node. |
| Slot | One drive pin and sense pin pair. `RC(row, col)` is the slot in the ZMK transform. |

A key has this circuit: `switch from DRa -> key diode -> SNn`.

### 2.2 Sense nodes

The sense nodes have the numbers 1 to 6. The numbers are in order. The node number is not always the same as the sense pin number.

| Node | Sense pin | Keys on the node |
|---|---|---|
| SN1 | DR1 | left r3 (c2 to c4, thumb out, thumb in) |
| SN2 | DR2 | right r1 |
| SN3 | DR3 | right r2 |
| SN4 | DR5 | right r3 (c2 to c4, thumb out, thumb in) |
| SN5 | DR6 | left r1 |
| SN6 | DR7 | left r2 and the encoder push |

DR4 drives keys, but it does not sense a node. For this reason, the board has 6 nodes and 7 pins.

Use this table or the grid in section 4 to find the pin for a node. ZMK identifies a pin only by its index in the `gpios` list.

### 2.3 Naming rules

The names `DR` and `SN` are local to this project. Neither ZMK nor QMK has a net-name convention for them.

| This project | ZMK and QMK term | Basis |
|---|---|---|
| DR1 to DR7 | row (driven pin) | ZMK charlieplex: "the row is always the driven pin" |
| SN1 to SN6 | column (receiving pin) | ZMK: "the column always the receiving pin". `RC(5,0)` is the 6th pin that drives the 1st pin. |
| Key diode, DR to SN | `row2col` | ZMK `diode-direction`: the cathodes are on the columns |
| Charlie diode and interrupt diode | no standard name | They are specific to this design |

Key positions use `c#` and `r#`. These names are physical. They are not electrical.

### 2.4 Why these names

The names `D` and `S` did not work:
- `D` is the name of the XIAO pad (`D0` to `D7`). The config already uses these pad names as keys. With `D`, the line `D4: DR3` becomes `D4: D3`.
- `S` is the reference name of the switches (`S1` to `S30`).

The example `soymilkyway.yaml` uses `P#` for the pin side and `D#` for the diode node. This name pair has the same `D` problem in this config. The names `DR` and `SN` do not conflict with other names.

Sources for the naming:
- The ZMK kscan docs (zmk.dev/docs/config/kscan).
- The ZMK `zmk,kscan-gpio-charlieplex` binding.
- The QMK page "How a Keyboard Matrix Works".
- The `soymilkyway.yaml` example in `refs/examples`.

## 3. How the circuit works

### 3.1 One scan step

![Scan principle](assets/02_scan_principle.svg)

The red box is the pin that is driven HIGH. The green box is the sense pin. The black arrows are diodes. The purple dot is the sense node. The purple box and dashed line are the wake path. The figure shows one key. The real board has 6 nodes.

1. One drive pin, DR_a, goes HIGH. All other pins are floating inputs with a pull-down. The firmware never drives a pin LOW.
2. A pressed key on node SN_n passes current through its key diode to that node.
3. The charlie diode of the node lifts its sense pin. The MCU reads that pin as HIGH while DR_a is driven. The MCU then reports `RC(a, sense pin)`.
4. The interrupt diode of the node also lifts INT. While the MCU sleeps, all pins stay HIGH and INT has a level interrupt. Any key press wakes the MCU.

The sense pins are SN1 to DR1, SN2 to DR2, SN3 to DR3, SN4 to DR5, SN5 to DR6, and SN6 to DR7.

The same 7 pins are the driven rows and the sensed columns. A key cannot pair a pin with its own node. The diagonal is empty, and 7 pins give 7 x 6 = 42 slots. The board uses 31 slots.

### 3.2 Sneak paths

![Sneak paths](assets/07_sneak_paths.svg)

A sneak path occurs when two keys, k(a,m) and k(m,b), are pressed together. The scan of the pair (a,b) then shows a false key. Current leaks through the idle node m.

- **One diode for each switch.** The leak crosses 2 diode drops. The sense pin reads 2.3 V to 2.4 V. A real press gives the same value. The firmware cannot tell them apart, and a ghost key occurs.
- **With the node array.** The leak also crosses the charlie diodes, for a total of 4 diode drops. The sense pin reads only 1.3 V to 1.5 V.

In the top path of the figure, the 4 diode drops are the real board. The bottom path has one diode for each switch (2 drops).

### 3.3 Voltage levels

![Voltage ladder](assets/08_voltage_ladder.svg)

At 3.3 V, the input thresholds are VIH = 2.31 V (0.7 VDD) and VIL = 0.99 V (0.3 VDD).

| Case | Voltage at the sense pin | Result |
|---|---|---|
| Real press (2 drops) | 2.2 V to 2.4 V | Reads HIGH, with a small margin (see section 6.3) |
| 2-drop sneak | 2.2 V to 2.4 V | The same as a real press: a ghost key |
| 3-drop sneak | about 1.8 V | In the undefined band |
| 4-drop sneak (this board) | 1.3 V to 1.5 V | Well below VIH: reads LOW |

The board depends on the gap between a real press and a 4-drop sneak.

Two rules protect this gap:
- Use silicon diodes of the 1N4148 class. Schottky diodes raise every sneak level toward VIH and add leakage. The gap then gets smaller at both ends.
- Keep the scan polarity: drive HIGH, and let the other pins float. A pin that is driven LOW can pull a node down. This can give a mid-rail level for a real two-key press. The stock driver reads its inputs with pull-downs, which matches this rule.

## 4. Matrix and pin map

### 4.1 Matrix grid

![7x7 matrix grid](assets/05_matrix_grid.svg)

The grid is the ZMK `RC(row, col)` map. The row is the pin that is driven. The column is the pin that receives. The second header line shows the node that returns to that pin. Each used cell shows the key name and its logical position (0 to 30) in the ZMK keymap. The cell color is the node. A grey cell is the diagonal, and a white cell is a free slot.

- The DR4 column is empty. DR4 is not a sense pin. This is the result of the rotation.
- 11 slots are free (42 - 31).
- The encoder push is on SN6. It is driven from DR6 in slot `RC(5,6)`.
- The grid is the 49-cell `zmk,matrix-transform` in the overlay, cell for cell.

This grid is the one place where the node numbers and pin numbers differ. Use it when you write the keymap.

### 4.2 MCU pin map

![MCU pin map](assets/06_pin_map.svg)

The blue lines connect an MCU pad (left) to the drive net it carries (right). The purple line is the wake net.

| Pad | Net | Keys it drives |
|---|---|---|
| D0 | DR1 | left c1 column; right c4 r3, c5 r2 |
| D3 | DR2 | left c2 column and r3; right thumb out |
| D4 | DR3 | left c3 column and r3; right c1 r1, thumb in |
| D6 | DR4 | left c4 column and r3; right c1 r2, c2 r1 |
| D5 | DR5 | left c5 column, thumb out; right c2 r2, c3 r1 |
| D2 | DR6 | left thumb in, encoder push; right c2 r3, c3 r2, c4 r1 |
| D1 | DR7 | right c3 r3, c4 r2, c5 r1 |
| D7 | INT | wake line from the 6 sense nodes (SN1 to SN6) |

All 7 drive pins keep an MCU pad. DR4 has no node, but pad D6 still carries it.

**Pin budget.** The XIAO nRF52840 Plus has 11 GPIOs. The 7 drive pins, INT, and the 2 encoder channels (A and B) use 10 of them. One GPIO is free. The spare pads are D13 and D17 to D19.

## 5. Design record

### 5.1 Options compared

![Design comparison: diodes for each design](assets/01_comparison.svg)

The bars show the diode count. The caption under each name shows the pin count. Green is the chosen design, orange is the alternative on file, and grey is the rest. Fewer pins usually need more diodes. Neither value alone ranks the designs.

| Design | Pins | Diodes | Sneak path | Wake | Stock ZMK | Verdict |
|---|---|---|---|---|---|---|
| Plain row x column | 12 | 31 | 2 drops | any pin | yes | most pins |
| Semi-charlieplex as built | 7 + INT | 45 | 4 drops (array) | INT rail | yes | baseline |
| **Rotated semi-charlieplex** | 7 + INT | **43** | 4 drops (array) | INT rail | yes | **chosen** |
| Improved square + dual wake | 10 | 44 | 3 to 4 drops | INT bus | yes | alternative on file |
| JDM + choke diodes | 8 | about 35 | choked by an extra diode | none (must poll) | no | rejected |
| Round-robin | 7 | 31 | needs 1.3 V for each diode | constant scan | yes | rejected |

### 5.2 Why the rotated design

The plain matrix has fewer diodes (31 and not 43). It also needs 12 pins and not 8. The XIAO has 11 GPIOs, so a plain matrix does not fit with the encoder pins. The rotated design is the only design in the table that fits, wakes from sleep, and works with stock ZMK.

A diode matrix is the conventional and most robust choice. A semi-charlieplex is less common. It is acceptable here for these reasons:
- ZMK supports it. No custom driver is necessary.
- The array diodes make a sneak path of 4 diode drops. This stays below the input threshold (section 3.3).
- The pin budget of this MCU leaves no other option.

The design has these costs:
- The voltage margin of a real press is small (section 6.3).
- You must use silicon diodes.
- The routing is more complex. Five mirror arms are not yet routed (section 6.2).
- A different ZMK release can change the encoder slot (section 6.2).

### 5.3 As built and rotated

![As-built board traces](assets/03_board_as_built.svg)

This figure uses the previous names. `K1` to `K7` are the 7 old sense nodes. The drive pins are `DR1` to `DR7`. Each colored line is one node rail. The green dashed lines are the 4 hop keys. They all land on the old K4 pad.

In the as-built board, a key cannot use the drive pin of its own node. Four keys had no free pin on their node. These keys are the left c2 r3, the right c2 r1, the right c3 r2, and the right thumb-in. The design moved each of them to the K4 node. Each hop key then needed a trace across the bridge to the K4 pad.

![Rotated board traces](assets/04_board_rotated.svg)

This figure uses the current names (SN1 to SN6). The hop keys are gone, and every label matches its rail color. The labels changed on the right half, on the left r3 keys, and on both thumb clusters.

The rotation rule is this: **a row drives from the pins that come after the sense pin of its node.** The old K4 then has no keys. The design removes the K4 array column (the charlie diode and the interrupt diode). The 6 remaining nodes are SN1 to SN6.

Net DR1 now has two islands: the left c1 column, and the right c4 r3 and c5 r2 keys. The MCU joins them. The dotted grey lines in the figure show this.

| | As built | Rotated |
|---|---|---|
| Array columns | 7 | 6 |
| Array diodes | 14 | 12 |
| Total diodes | 45 | 43 |
| Hop keys | 4 | 0 |
| Drive pins | 7 + INT | 7 + INT |

The pin count does not change. The rotation removes diodes and trace detours. It does not remove MCU pins.

### 5.4 Alternative: improved square matrix

The improved square matrix (kbd.news 1415) with dual wake (kbd.news 1810) is the same diode network as the rotated design on this board. The design moves each isolation diode to the other end of its rail.

| | Rotated semi-charlieplex (chosen) | Improved square |
|---|---|---|
| Diode count | 31 key + 6 charlie + 6 INT = 43 | 31 key + 7 segment + 6 IRQ = 44 |
| Genuine press | key + charlie = 2 drops | segment + key = 2 drops |
| Sneak path | 4 drops, 1.3 V to 1.5 V at the far pin | 4 drops, the same level |
| Pins and slots | 10 pins, 42 slots | the same |
| Firmware | stock charlieplex driver | stock driver, the same slot map |

The improved square gives no benefit here. It has the same pins and margins, and one more diode. It stays on file as a fallback.

If the rotated design has a margin problem in a measurement, do these steps:
1. Move the 6 isolation diodes to the pin ends of the 7 column rails. These are the segment diodes. The direction is sense to pin.
2. Add the sixth IRQ diode.
3. Connect the sense rails directly to the pins.

The firmware and slot map do not change. Before you order parts, check that the segment direction in the kbd.news 1415 article matches this derivation. The reverse direction blocks sneak paths earlier and breaks nothing.

### 5.5 Wake options

- **pete-dual wake (ZMK PR 1694).** All 7 pins idle HIGH, and INT has a level interrupt. A key press feeds INT through the key and its IRQ diode. This board already does this.
- **wolfwood wake (kbd.news 1810, original).** One extra wake-feed pin drives all 7 drive rails through 7 diodes. The scan pins sleep as low inputs with edge interrupts on each pin. It needs 7 extra diodes and a custom driver, because the stock driver idles the pins HIGH. This design is rejected. The wolfwood variant has 45 diodes and 1 extra pin.

An older figure of 38 diodes for the square variant counted the scan diodes only.

### 5.6 Rejected designs

- **JDM + choke diodes** (kbd.news 1391 and 2906): it needs about 35 diodes, and it has no wake function. The MCU must poll.
- **Round-robin** (kbd.news 1400): it needs 1.25 V to 1.3 V for each diode. No diode gives this at 3.3 V on a battery.

Sources for the comparison: kbd.news 1391, 1400, 1415, 1810 and 2906, ZMK PR 1694, and the `soymilkyway.yaml` and chuck `config.yaml` examples.

## 6. Status, risks, and open items

This section records uncertain facts. The sentences are not in strict STE, because the uncertainty is the content.

### 6.1 Verified

- **Netlist.** An audit found 31 unique (drive, node) pairs, 43 diodes, and no diagonal pairs. This audit ran before the renumbering to SN1 to SN6. After the renumbering, the built PCB matched the previous build when the SN names were mapped back. The renumbering did not change the connections.
- **Driver behavior.** The source file `kscan_gpio_charlieplex.c` (ZMK main) shows these facts. All pins are inputs. One pin is driven HIGH. Nothing is driven LOW. The inputs read with pull-downs. With INT set, the idle state is all pins HIGH with a level interrupt on INT.
- **Overlay properties.** `gpios`, `interrupt-gpios`, `wakeup-source`, and the GPIO flags in the overlay match ZMK main.

### 6.2 Open items

- **Routes.** The left half and the mirror arms R4, R6, and R8 are routed. The mirror arms R1, R2, R3, R5, and R7 need hand-routing in KiCad.
- **INT trace.** The MCU is front-only and not reversible. The INT bus on the back copper does not reach MCU pad 8. Route this connection by hand.
- **Slot count.** The kscan page says that n pins give (n-1)(n-2) keys when `interrupt-gpios` is set. The ZMK main source gives n(n-1) = 42. If the pinned ZMK release follows the docs, only the encoder push at `RC(5,6)` is affected. Check the release before you build.
- **Pad constants.** The `&xiao_d` pad-to-GPIO constants in the overlay are not verified. No ZMK checkout was available.
- **Encoder position.** The encoder does not fit at the bottom center. The space is about 9 mm high at the center line, and the encoder needs 15 mm. The cause is the diode array and the notch edge. Options: move the diode array, lower the bottom edge, or use the free spot at about x = 229 mm. This item needs a decision.

### 6.3 Open measurement

A real press gives 2.2 V to 2.4 V at the sense pin. The threshold VIH is 2.31 V. The margin is 0 V to 0.1 V, and it can be zero. No hardware measurement supports these numbers. Measure one prototype chain press (the kbd.news 1391 method) before you order parts. Both the rotated design and the improved square depend on this value.

## 7. Notes for maintainers

- The figures in `assets/` are static SVG files. They are not generated from `config.yaml`. If the netlist changes, update the figures by hand.
- Figure 03 uses the previous names (`K1` to `K7`). All other figures use `DR` and `SN`.
- The nodes were renumbered from 1, 2, 3, 5, 6, 7 to 1 to 6. The old and new numbers are:

| Old node | New node |
|---|---|
| K1 | SN1 |
| K2 | SN2 |
| K3 | SN3 |
| K4 | (removed) |
| K5 | SN4 |
| K6 | SN5 |
| K7 | SN6 |
