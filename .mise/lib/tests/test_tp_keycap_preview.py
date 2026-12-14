"""Check that the preview changes only the intended model entries."""

import pytest  # ty: ignore[import-not-found]
from tp_keycap import TpKeycapError, make_preview

SWITCH = """(footprint "ceoloide:switch_choc_v1_v2"
  (property "Reference" "S23")
  (property "Value" "A (key")
  (model "switch.step" (offset (xyz 0 0 0)))
  (model "socket.step")
  (model "trackpoint_keycap_mbk_black_stagger_2.375_small.step")
  (pad "1" smd rect (at 1 2)))"""
PCB = f"(kicad_pcb\n\t{SWITCH}\n\t{SWITCH.replace('S23', 'S24')}\n)"


def test_preview_replaces_only_selected_keycap():
    result = make_preview(
        PCB,
        {"S23": "prototype.step"},
        (0, 180, 0),
        (0, 0, -8),
    )
    assert '(model "${KIPRJMOD}/prototype.step"' in result
    assert "(offset (xyz 0 0 -8))" in result
    assert "(rotate (xyz 0 180 0))" in result
    assert result.count('(model "switch.step"') == 2
    assert result.count('(model "socket.step")') == 2
    assert SWITCH.replace("S23", "S24") in result
    assert result.count('(pad "1" smd rect (at 1 2))') == 2


def test_preview_rejects_missing_target():
    with pytest.raises(TpKeycapError, match="S99"):
        make_preview(PCB, {"S99": "prototype.step"}, (0, 0, 0), (0, 0, 0))


def test_preview_ignores_parens_in_quotes():
    extra = '\n(segment "odd (name" (a 1))\n'
    noisy = PCB.replace("S24", 'S24 "odd (name"') + extra
    result = make_preview(noisy, {"S23": "p.step"}, (0, 0, 0), (0, 0, 0))
    assert result.count(extra) == 1
    assert result.count("${KIPRJMOD}/p.step") == 1
