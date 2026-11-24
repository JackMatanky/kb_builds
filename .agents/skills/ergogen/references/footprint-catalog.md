<!-- Source: ceoloide/ergogen v4.3.0 src/footprints/index.js and kb_footprints/ -->
# Footprint Catalog

For authoring, converting, or migrating footprint `.js` files, use `ergogen-footprint-creator` (`kb_footprints/.agents/skills/ergogen-footprint-creator/`).

## Built-in Ergogen Footprints

- **Switches:** `alps`, `choc`, `chocmini`, `mx`, `omron`
- **Components:** `button`, `diode`, `jstph`, `jumper`, `oled`, `pad`, `promicro`, `rgb`, `rotary`, `scrollwheel`, `slider`, `trrs`, `via`

## Local Custom Footprints (`kb_footprints`)

Boards in `kb_builds` load custom KiCad 8 footprints from `../kb_footprints/ergogen/*.js`.
Always set `template: kicad8` and `meta.engine: 4.1.0` or higher when using them.
Run `ergogen` on the input folder, not on `config.yaml` alone, so custom footprints are loaded.
