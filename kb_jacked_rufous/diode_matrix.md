# Jacked Rufous Flex: Diode Matrix & Encoder Pinout

This document records the switch matrix, encoder pinout, SPDT toggle switch,
flex-bridge sizing, and mechanical layout for the flexible (`1.2 mm` FR-4, `10°`
tented) configs in `ergogen/`:

- `config.yaml`: Main 3-island board with a `40 × 50 mm` center island,
  horizontal `nice!view`, coplanar scrollwheel pads on bottom elbows, and 2-leg
  main flex bridges (`width = 6.0 mm`, `slot_width = 3.0 mm`, `L = 32.5 mm`).
  Both `RST1` (left `c1_r1`) and `SW1` (SPDT toggle, right `c1_r1`) sit on
  `F.Cu` with `F.Cu`-only bridge and wing routing.
- `versions/config_shorter_center.yaml`: Shorter `40 × 44.5 mm` center island
  (`-5.5 mm` height) with horizontal `nice!view`, `JST1` exiting straight down,
  `TR1` beside `JST1`, `H7`/`H8` at `(±10.95, -19.5)`, raised/inward scrollwheels
  (`sw_shift_x = -37.5`, `sw_shift_y = -37.5`) with zero case-perimeter overlap,
  and `F.Cu`-only 2-leg bridges (`width = 6.5 mm`, `slot_width = 2.5 mm`,
  `H = 43.0 mm`, `L = 29.2 mm`). Both `RST1` and `SW1` sit on `F.Cu`.
- `versions/config_charlieplex_flex_3_island.yaml` and
  `versions/config_charlieplex_flex_5_island.yaml`: Earlier 3-island and
  5-island `50 × 50 mm` center-island references.

All three prototypes generate each flex bridge as one closed path with
`outlines/flex_bridge.js` on mirrored `neck_main` (and `neck_thumb` on `5i`)
zones. Every config keeps `mirror_distance = 5.35 × key_size_x = 96.3 mm`, sets
`settings.board.thickness: 1.2`, and shares a `50 × 50 mm` center island
(`y ∈ [-29.5, +20.5]` relative to `ref_top_center`):

- `PWR1` flush on the top edge
- `MCU1` (`Seeed XIAO nRF52840 Plus`) with horizontal `DISP1` (`nice!view`,
  header on the right)
- 4-corner mounting holes (`H1`/`H2` via mirrored `hole_center_top` at
  `(±21.5, +17.0)` and `H3`/`H4` via mirrored `hole_center_bot` at
  `(±21.5, -26.0)` for a `43.0 × 43.0 mm` stance)
- Staggered 12-diode charlieplex array below `MCU1`
- `TR1` (TrackPoint reset circuit) centered under the diode array, flanked by
  `JST1` (battery connector on the left) and `CONN1` (TrackPoint FFC parallel to
  the right wall, opening facing `+X`, clear of the main bridge exit)
- `RST1` flush on the bottom edge

The matrix uses the same 7-pin rotated semi-charlieplex (`P1`–`P7` + `INT`) as
`kb_jacked_rufous`. It extends the matrix from 31 to **32 switches** (30 keys
and 2 roller encoder push switches).

## 1. Sense Nodes

| Node | Sense Pin | Keys on Node                                                        |
| ---- | --------- | ------------------------------------------------------------------- |
| `R1` | `P6`      | Left row `r1` (`c1`–`c5`)                                           |
| `R2` | `P7`      | Left row `r2` (`c1`–`c5`) and **left encoder click (`P6`, `R2`)**   |
| `R3` | `P1`      | Left row `r3` (`c2`–`c4`, `thumb_out`, `thumb_in`)                  |
| `R4` | `P2`      | Right row `r1` (`c1`–`c5`)                                          |
| `R5` | `P3`      | Right row `r2` (`c1`–`c5`) and **right encoder click (`P2`, `R5`)** |
| `R6` | `P5`      | Right row `r3` (`c2`–`c4`, `mirror_thumb_out`, `mirror_thumb_in`)   |

Rules:

1. Never pair a drive pin `Pa` with the sense node `Rn` that returns to `Pa`.
   - Left encoder click `(P6, R2)` is valid because `R2` senses `P7`.
   - Right encoder click `(P2, R5)` is valid because `R5` senses `P3`.
2. `P4` is drive-only and has no sense node.
3. Both encoder clicks reuse drive pins already present on their thumb islands
   (`P6` on `thumb_in`, `P2` on `mirror_thumb_out`). Each 5-island thumb flex
   bridge stays at 7 nets.

## 2. XIAO nRF52840 Plus Pin Assignments

Left and right encoder channels stay on their own physical sides of `MCU1`
(`D5`/`D6` on the left, `D7`/`D17` on the right). Top-left pads `D0`/`D11`
carry the side-actuated SPDT toggle switch (`TGL_B`/`TGL_A`) directly across
the top of `MCU1` to the right bridge, followed by the contiguous matrix block
`P4, INT, P2, P3, P5, P1, P7, P6` on `D1..D15` (`P1`/`P6` use `NFC1`/`NFC2`
with `nfct-pins-as-gpios` enabled in ZMK).

| XIAO Pad                             | nRF52840 GPIO                      | Net                   | Function                                                       |
| ------------------------------------ | ---------------------------------- | --------------------- | -------------------------------------------------------------- |
| `D14` (pad 18)                       | `P0.09` (`NFC1`)                   | `P1`                  | Matrix drive / `R3` sense (requires `nfct-pins-as-gpios`)      |
| `D2` (pad 3)                         | `P0.28`                            | `P2`                  | Matrix drive / `R4` sense                                      |
| `D13` (pad 17)                       | `P1.01`                            | `P3`                  | Matrix drive / `R5` sense                                      |
| `D1` (pad 2)                         | `P0.03`                            | `P4`                  | Matrix drive (drive-only)                                      |
| `D3` (pad 4)                         | `P0.29`                            | `P5`                  | Matrix drive / `R6` sense                                      |
| `D15` (pad 19)                       | `P0.10` (`NFC2`)                   | `P6`                  | Matrix drive / `R1` sense (requires `nfct-pins-as-gpios`)      |
| `D4` (pad 5)                         | `P0.04`                            | `P7`                  | Matrix drive / `R2` sense                                      |
| `D12` (pad 16)                       | `P0.19`                            | `INT`                 | Wake interrupt                                                 |
| `D6` (pad 7)                         | `P1.11`                            | `RE_L_A`              | Left roller encoder channel A (left side)                      |
| `D5` (pad 6)                         | `P0.05`                            | `RE_L_B`              | Left roller encoder channel B (left side)                      |
| `D7` (pad 8)                         | `P1.12`                            | `RE_R_A`              | Right roller encoder channel A (right side)                    |
| `D17` (pad 21)                       | `P1.03`                            | `RE_R_B`              | Right roller encoder channel B (right side)                    |
| `D10` / `D19` / `D9` (pads 11/23/10) | `P1.15` / `P1.07` / `P1.14`        | `CS` / `SCK` / `MOSI` | Horizontal `nice!view` SPI (`pinctrl` remap, active-high `CS`) |
| `D18` / `D8` (pads 22/9)             | `P1.05` / `P1.13`                  | `TPC` / `TPD`         | TrackPoint PS/2 clock / data (`ps2_uart` `UART_RX` on `P1.13`) |
| `D11` (pad 15), `D0` (pad 1)         | `P0.15`, `P0.02`                   | `TGL_A` / `TGL_B`     | Side-actuated SPDT toggle throws (`SW1`, common to `GND`)      |

## 3. Flex-Bridge Net Budgets & Geometry

`JST1` sits on the center island, so battery power (`RAW`) does not cross any
flex bridge. Only low-current signals and encoder `GND` cross the bridges.

- **Main flex bridges (`3i`, `3i_sw`, `5i`)**: Mirrored `flex_bridge` on
  `neck_main` (`legs = 2`, `width = 6.0 mm`, `slot_width = 3.0 mm`,
  `height = 46.0 mm`, `y ∈ [-25.5, +20.5]`, `turn_fillet = 2.5 mm`, automatic
  `180°` slot fillet `1.44 mm`, `exit_y = 12.5 mm` placing the exit center at
  `y = +10.0 mm`, `wall_fillet = 5.0 mm`, `top_wall_fillet = 5.5 mm`,
  `left_reach = 4.86 mm`, `left_wall_angle = 22°`, `W_gap = 22.86 mm`).
  - Active leg lengths are `[32.5, 32.5] mm`. At `1.2 mm` FR-4 and `10°` tent
    with `dz_err = 0`, `flex_bridge.py` reports `vM = 0.187%` (`33.6 MPa`) and
    `γ = 0.341%` (`SAFE`).
  - Upper funnel sweeps up to the `c5_r1` corner and top center wall while the
    lower funnel clears `CONN1` on the right center wall.
- **Scrollwheel arms (`3i_sw`)**: Rigid coplanar L-arms (`_sw_arms`) attach
  both scrollwheel pads directly to the bottom of the center island (`0°` tilt).
- **Thumb flex bridges (`5i`)**: Mirrored `flex_bridge` on `neck_thumb`
  (`shift: [-32.75, -42.0]`, `legs = 4`, `width = 4.0 mm`,
  `slot_width = 2.5 mm`, `height = 27.0 mm`, `y ∈ [-55.5, -28.5]` flush with
  `_scrollwheel_pad`, `exit_y = 6.9 mm`, automatic slot fillet `1.20 mm`,
  `W_gap = 28.65 mm`).
  - Active leg lengths are `[18.4, 18.4, 23.0, 23.0] mm`. At `1.2 mm` FR-4 and
    `10°` tent with `dz_err = 0`, `flex_bridge.py` reports `vM = 0.143%`
    (`25.8 MPa`) and `γ = 0.271%` (`SAFE`).

Audit any config with `mise run flex-bridge --config <config.yaml>`.

| Flex Bridge                | Nets                                                              | Max / Layer | Leg Width | Stagger Min | Leg Length(s)    | Legs |        Gap |
| -------------------------- | ----------------------------------------------------------------- | ----------: | --------: | ----------: | ---------------- | ---: | ---------: |
| `config` Left main         | `P1`–`P6`, `R1`–`R3`, `RST`, `GND` (**11**, `F.Cu` only)          |          11 |  `6.0 mm` |   `5.35 mm` | `32.5 mm`        |    2 | `22.86 mm` |
| `config` Right main        | `P1`–`P7`, `R4`–`R6`, `TGL_A`, `TGL_B`, `GND` (**13**, `F.Cu` only) |        13 |  `6.0 mm` |   `6.00 mm` | `32.5 mm`        |    2 | `22.86 mm` |
| `shorter_center` Left main | `P1`–`P6`, `R1`–`R3`, `RST`, `GND` (**11**, `F.Cu` only)          |          11 |  `6.5 mm` |   `5.35 mm` | `29.2 mm`        |    2 | `23.36 mm` |
| `shorter_center` Right main | `P1`–`P7`, `R4`–`R6`, `TGL_A`, `TGL_B`, `GND` (**13**, `F.Cu` only) |       13 |  `6.5 mm` |   `6.00 mm` | `29.2 mm`        |    2 | `23.36 mm` |
| `3i` Left main             | `P1`–`P6`, `R1`–`R3`, `RE_L_A`, `RE_L_B`, `GND` (**12**)          |           6 |  `6.0 mm` |   `3.55 mm` | `32.5 mm`        |    2 | `22.86 mm` |
| `3i` Right main            | `P1`–`P7`, `R4`–`R6`, `RE_R_A`, `RE_R_B`, `GND` (**13**)          |           7 |  `6.0 mm` |   `3.95 mm` | `32.5 mm`        |    2 | `22.86 mm` |
| `5i` Left main             | `P1`–`P5`, `R1`–`R3` (**8**)                                      |           4 |  `6.0 mm` |   `2.60 mm` | `32.5 mm`        |    2 | `22.86 mm` |
| `5i` Right main            | `P1`, `P3`–`P7`, `R4`–`R6` (**9**)                                |           5 |  `6.0 mm` |   `3.00 mm` | `32.5 mm`        |    2 | `22.86 mm` |
| `5i` Left thumb            | `P5`, `P6`, `R3`, `R2`, `RE_L_A`, `RE_L_B`, `GND` (**7**)         |           4 |  `4.0 mm` |   `2.75 mm` | `18.4 / 23.0 mm` |    4 | `28.65 mm` |
| `5i` Right thumb           | `P2`, `P3`, `R6`, `R5`, `RE_R_A`, `RE_R_B`, `GND` (**7**)         |           4 |  `4.0 mm` |   `2.75 mm` | `18.4 / 23.0 mm` |    4 | `28.65 mm` |

## 4. Mounting Holes

| Prototype                                       |    Center Island | Scrollwheel Pads (per side) |                           Finger Wings (per side) |   Thumb Islands (per side) |  Total |
| ----------------------------------------------- | ---------------: | --------------------------: | ------------------------------------------------: | -------------------------: | -----: |
| 3-island (`versions/config_3i.yaml`)            | 4 (`43 × 43 mm`) |                           — | 4 (`top_left`, `top_inner`, `bot_outer`, `thumb`) |                          — | **12** |
| 3-island + center rollers (`config_3i_sw.yaml`) | 4 (`43 × 43 mm`) |      2 (`sw_top`, `sw_bot`) | 4 (`top_left`, `top_inner`, `bot_outer`, `thumb`) |                          — | **16** |
| 5-island (`versions/config_5i.yaml`)            | 4 (`43 × 43 mm`) |                           — |          3 (`top_left`, `top_inner`, `bot_outer`) | 2 (`thumb`, `thumb_inner`) | **14** |
