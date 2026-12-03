# Jacked Rufous Flex: Diode Matrix & Encoder Pinout

This document records the switch matrix, encoder pinout, flex-bridge sizing, and
mechanical layout for the two flexible (`1.2 mm` FR-4, `10°` tented) prototypes
in `ergogen/`:

- `config_3i.yaml`: 3-island board with a tight `50 × 62 mm` center island,
  contoured wings (Option C mirrored rollers rotated `-90°` in the skipped
  `c5_r3` pockets), and mid-entry main flex bridges (`legs = 2`, `width =
  6.5 mm`, uniform `slot_width = 3.0 mm`, `left_reach = 6.03 mm`, `W_gap =
  25.0 mm`, curved `-22°` wing and center G1 biarc upper funnels entering at
  `dy = +4.64 mm`, zero protrusion above or below the `62 mm` center envelope).
- `config_5i.yaml`: 5-island board with the same `50 × 62 mm` center
  island, contoured finger wings, and mid-entry main flex bridges, plus
  decoupled thumb clusters on strengthened `N = 2` thumb flex bridges (`L =
  35.2 mm`, `width = 4.6 mm`, uniform `3.0 mm` slots, angled curved funnels
  directly into `c4_r3` at `-22°` and `thumb_out` at `-34°`, `W_gap = 18.7 mm`)
  and Option B mirrored rollers rotated `+90°` on the thumb islands.

Both prototypes generate each flex bridge as a single continuous closed path via
`outlines/flex_bridge.js` on mirrored `neck_main` / `neck_thumb` zones (no
multi-part leg/bend unions or rectangular thumb tabs), using original
`mirror_distance = 5.35 × key_size_x = 96.3 mm` and sharing a decluttered
`50 × 62 mm` center island (`y ∈ [-41.5, +20.5]` relative to `ref_top_center`)
with `settings.board.thickness: 1.2` so both main flex bridges enter at the
`c5_r1`/`c5_r2` midpoint (`dy = +4.64 mm`, `y ∈ [+1.39, +7.89]` throat,
clearing `H1`/`H2` at `y = +17.0` and routing around `DISP1` / `MCU1`):

- `PWR1` (flush top edge)
- `MCU1` (`Seeed XIAO nRF52840 Plus`) with horizontal `DISP1` (`nice!view`,
  header on the right)
- Full-width 4-corner mounting holes (`H1`/`H2` via mirrored `hole_center_top`
  at `(±21.5, +17.0)` clearing `DISP1`/`MCU1`, `H3`/`H4` via mirrored
  `hole_center_bot` at `(±21.5, -38.0)` flanking `RST1` — `43.0 × 55.0 mm`
  stance)
- Closed-gap 12-diode charlieplex array below the mid-center highway
- `TR1` (TrackPoint reset circuit) centered under the diode array, flanked by
  `JST1` (battery connector, mid-left) and `CONN1` (TrackPoint FFC parallel to
  the right center wall, opening facing `+X`), with `RST1` flush at bottom

The matrix uses the same 7-pin rotated semi-charlieplex (`P1`–`P7` + `INT`) as
`kb_jacked_rufous`, extended from 31 to **32 switches** (30 keys + 2 roller
encoder push switches).

## 1. Sense Nodes

| Node | Sense Pin | Keys on Node |
|---|---|---|
| `R1` | `P6` | Left row `r1` (`c1`–`c5`) |
| `R2` | `P7` | Left row `r2` (`c1`–`c5`) and **left encoder click (`P6`, `R2`)** |
| `R3` | `P1` | Left row `r3` (`c2`–`c4`, `thumb_out`, `thumb_in`) |
| `R4` | `P2` | Right row `r1` (`c1`–`c5`) |
| `R5` | `P3` | Right row `r2` (`c1`–`c5`) and **right encoder click (`P2`, `R5`)** |
| `R6` | `P5` | Right row `r3` (`c2`–`c4`, `mirror_thumb_out`, `mirror_thumb_in`) |

Rules:

1. Never pair a drive pin `Pa` with the sense node `Rn` that returns to `Pa`.
   - Left encoder click `(P6, R2)` is valid (`R2` senses `P7`).
   - Right encoder click `(P2, R5)` is valid (`R5` senses `P3`).
2. `P4` is drive-only and has no sense node.
3. Both encoder clicks reuse drive pins already present on their thumb islands
   (`P6` on `thumb_in`, `P2` on `mirror_thumb_out`), keeping each 5-island
   thumb flex bridge at 7 nets.

## 2. XIAO nRF52840 Plus Pin Assignments

Left and right encoder channels are kept on their own physical sides of `MCU1`
(`D5`/`D15` on left, `D7`/`D17` on right) to avoid cross-MCU encoder routing.

| XIAO Pad | nRF52840 GPIO | Net | Function |
|---|---|---|---|
| `D3` (pad 4) | `P0.29` | `P1` | Matrix drive / `R3` sense |
| `D12` (pad 16) | `P0.19` | `P2` | Matrix drive / `R4` sense |
| `D2` (pad 3) | `P0.28` | `P3` | Matrix drive / `R5` sense |
| `D1` (pad 2) | `P0.03` | `P4` | Matrix drive (drive-only) |
| `D13` (pad 17) | `P1.01` | `P5` | Matrix drive / `R6` sense |
| `D4` (pad 5) | `P0.04` | `P6` | Matrix drive / `R1` sense |
| `D14` (pad 18) | `P0.09` (`NFC1`) | `P7` | Matrix drive / `R2` sense *(requires `nfct-pins-as-gpios`)* |
| `D6` (pad 7) | `P1.11` | `INT` | Wake interrupt |
| `D5` (pad 6) | `P0.05` | `RE_L_A` | Left roller encoder channel A (left side) |
| `D15` (pad 19) | `P0.10` (`NFC2`) | `RE_L_B` | Left roller encoder channel B *(requires `nfct-pins-as-gpios`)* |
| `D7` (pad 8) | `P1.12` | `RE_R_A` | Right roller encoder channel A (right side) |
| `D17` (pad 21) | `P1.03` | `RE_R_B` | Right roller encoder channel B (right side) |
| `D10` / `D19` / `D9` (pads 11/23/10) | `P1.15` / `P1.07` / `P1.14` | `CS` / `SCK` / `MOSI` | Horizontal `nice!view` SPI (`pinctrl` remap, active-high `CS`) |
| `D18` / `D8` (pads 22/9) | `P1.05` / `P1.13` | `TPC` / `TPD` | TrackPoint PS/2 clock / data (`ps2_uart` `UART_RX` on `P1.13`) |
| `D0` (pad 1), `D11` (pad 15) | `P0.02`, `P0.15` | *(unused)* | Spare top-left pads |

## 3. Flex-Bridge Net Budgets & Geometry

With `JST1` on the center island, no battery power (`pos`) crosses either main
flex bridge (only low-current signals and encoder `GND`).

- **Main flex bridges (both boards)**: Mirrored `flex_bridge` on `neck_main`
  (`legs = 2`, `width = 6.5 mm`, uniform `slot_width = 3.0 mm` between legs and
  to the center island, automatic `180°` inner slot fillet `1.44 mm`, U-turn
  `turn_fillet = 2.5 mm`, `exit_y = 15.14 mm`, `wall_fillet = 5.5 mm`,
  `top_wall_fillet = 9.6 mm`, `left_reach = 6.03 mm`, `left_wall_angle = 22°`,
  `W_gap = 25.0 mm` at original `mirror_distance = 96.3 mm`):
  - Center side: uniform `3.0 mm` slot cap (`R = 1.50 mm`) below + `9.6 mm`
    G1 biarc upper funnel rising to `dy = +17.49 mm` (just below the top corner
    fillet).
  - Wing side (`-22°` edge at `c5_r1`/`c5_r2` midpoint `dy = +4.64 mm`):
    tangent curved funnel (`-3.71 mm` lower wing contact unchanged, upper biarc
    rising to `dy = +16.79 mm` at the `c5_r1` top corner).
  - Equal center-to-center torsional leg lengths of `42.89 mm` (`vM = 0.15% /
    26.5 MPa` at `dz_err = 0`; `0.28% / 51.2 MPa`, `γ = 0.40%` at `dz_err =
    +0.5 mm`, both `SAFE`).
- **Thumb flex bridges (5-island)**: Mirrored `flex_bridge` on `neck_thumb`
  (`rotate: 90`, `legs = 2`, `width = 4.6 mm`, `H = 39.8 mm` / `L = 35.2 mm`,
  uniform `slot_width = 3.0 mm` matching `_neck_main` with `3.0 mm` outer U-turn
  clearance, automatic `180°` inner fillet `1.44 mm`, `turn_fillet = 2.5 mm`,
  `wall_fillet = 2.2 mm`, `top_wall_fillet = 3.5 mm`, `reach = 4.75 mm` /
  `right_wall_angle = 22°` into `c4_r3`, `left_reach = 1.71 mm` /
  `left_wall_angle = 34°` into `thumb_out`, `W_gap = 18.7 mm`; `vM = 0.18% /
  32.2 MPa` at `dz_err = 0`, `SAFE`; `0.39% / 69.4 MPa` at `dz_err = +0.5 mm`).

Audit both configs anytime via `mise run flex-bridge --config <config.yaml>`.

| Flex Bridge | Nets | Max / Layer | Leg Width | Leg Length(s) | Geometry | Legs | Gap |
|---|---|---:|---:|---:|---|---:|---:|
| Left main | `P1`–`P6`, `R1`–`R3`, `RE_L_A`, `RE_L_B`, `GND` (**12**) | 6 | `6.5 mm` | `42.89 mm` | Uniform `3.0 mm` slots + `-22°` wing funnel (`top_wall_fillet=9.6`) | 2 | `25.0 mm` |
| Right main | `P1`–`P7`, `R4`–`R6`, `RE_R_A`, `RE_R_B`, `GND` (**13**) | 7 | `6.5 mm` | `42.89 mm` | Mirrored `neck_main` (`asym: both`) | 2 | `25.0 mm` |
| Left thumb (5-island) | `P5`, `P6`, `R3`, `R2`, `RE_L_A`, `RE_L_B`, `GND` (**7**) | 4 | `4.6 mm` | `35.2 mm` | Uniform `3.0 mm` slots + angled curved funnels (`-22°` wing / `-34°` thumb) | 2 | `18.7 mm` |
| Right thumb (5-island) | `P2`, `P3`, `R6`, `R5`, `RE_R_A`, `RE_R_B`, `GND` (**7**) | 4 | `4.6 mm` | `35.2 mm` | Mirrored `neck_thumb` (`asym: both`) | 2 | `18.7 mm` |

## 4. Mounting Holes

| Prototype | Center Island | Finger Wings (per side) | Thumb Islands (per side) | Total |
|---|---:|---:|---:|---:|
| 3-island (`config_3i.yaml`) | 4 (`H1`–`H4`, `43 × 55 mm`) | 4 (`top_left`, `top_inner`, `bot_outer`, `thumb`) | — | **12** |
| 5-island (`config_5i.yaml`) | 4 (`H1`–`H4`, `43 × 55 mm`) | 3 (`top_left`, `top_inner`, `bot_outer`) | 2 (`thumb`, `thumb_inner`) | **14** |
