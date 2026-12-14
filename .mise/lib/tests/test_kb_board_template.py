"""Tests for templates/kb_board.js against the pinned stock kicad8 template."""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
TEMPLATE = REPO / "templates/kb_board.js"
HARNESS = Path(__file__).resolve().parent / "fixtures/template_harness.js"

PARAMS = {
    "name": "test_board",
    "version": "1.2.3",
    "author": "Tester",
    "nets": ['(net 0 "")', '(net 1 "GND")'],
    "footprints": ['(footprint "a")', "(segment (start 1 2) (end 3 4))"],
    "outlines": {"main": "(gr_line (start 0 0) (end 1 1))"},
}
DATE = re.compile(r'\(date "[^"]*"\)')


@pytest.fixture(scope="module")
def ergogen_dir() -> Path:
    """Directory of the pinned Ergogen install, or skip."""
    r = subprocess.run(
        ["mise", "where", "http:ergogen"],
        cwd=REPO,
        capture_output=True,
        text=True,
    )
    path = Path(r.stdout.strip())
    if r.returncode != 0 or not (path / "src/templates/kicad8.js").is_file():
        pytest.skip("pinned ergogen is not installed; run mise install")
    return path


def run_harness(
    ergogen_dir: Path, source: str, mode: str, payload: dict
) -> dict:
    """Run the harness with the pinned node and return its JSON answer."""
    r = subprocess.run(
        [
            "mise",
            "exec",
            "--",
            "node",
            str(HARNESS),
            str(ergogen_dir),
            source,
            mode,
            json.dumps(payload),
        ],
        cwd=REPO,
        capture_output=True,
        text=True,
    )
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def body(ergogen_dir: Path, source: str = str(TEMPLATE), **custom) -> dict:
    """Render body() with PARAMS and optional custom params."""
    payload = dict(PARAMS)
    if custom:
        payload["custom"] = custom
    return run_harness(ergogen_dir, source, "body", payload)


def test_stock_hash_matches_pinned_file(ergogen_dir):
    recorded = re.search(r"Stock sha256: ([0-9a-f]{64})", TEMPLATE.read_text())
    assert recorded, "kb_board.js must record the stock sha256"
    stock = (ergogen_dir / "src/templates/kicad8.js").read_bytes()
    assert hashlib.sha256(stock).hexdigest() == recorded.group(1), (
        "Pinned kicad8.js changed. Review the change, port it to "
        "kb_board.js, then update the recorded hash."
    )


def test_outline_matches_stock(ergogen_dir):
    mine = run_harness(
        ergogen_dir, str(TEMPLATE), "outline", {"layer": "Edge.Cuts"}
    )
    stock = run_harness(ergogen_dir, "stock", "outline", {"layer": "Edge.Cuts"})
    assert mine["ok"] and stock["ok"]
    assert mine["text"] == stock["text"]
    assert "gr_arc" in mine["text"] and "gr_circle" in mine["text"]


@pytest.mark.parametrize("custom", [None, {}])
def test_body_matches_stock_without_params(ergogen_dir, custom):
    payload = dict(PARAMS)
    if custom is not None:
        payload["custom"] = custom
    mine = run_harness(ergogen_dir, str(TEMPLATE), "body", payload)
    stock = run_harness(ergogen_dir, "stock", "body", payload)
    assert mine["ok"] and stock["ok"]
    assert DATE.sub("(date)", mine["text"]) == DATE.sub("(date)", stock["text"])
    today = DATE.search(mine["text"]).group(0)
    assert today == DATE.search(stock["text"]).group(0)


def test_header_params(ergogen_dir):
    r = body(
        ergogen_dir,
        paper="A4",
        thickness=1.2,
        date="2026-01-01",
        comments=["first", "second"],
    )
    assert r["ok"], r
    text = r["text"]
    assert '(paper "A4")' in text
    assert "(thickness 1.2)" in text
    assert '(date "2026-01-01")' in text
    assert (
        '    (company "Tester")\n    (comment 1 "first")\n    (comment 2 "second")\n  )'
        in text
    )


def test_header_params_change_only_header(ergogen_dir):
    mine = body(ergogen_dir, paper="A4", thickness=1.2, date="2026-01-01")
    stock = run_harness(ergogen_dir, "stock", "body", dict(PARAMS))
    changed = [
        (a, b)
        for a, b in zip(mine["text"].split("\n"), stock["text"].split("\n"))
        if a != b
    ]
    assert len(changed) == 3  # thickness, paper, date
    assert len(mine["text"].split("\n")) == len(stock["text"].split("\n"))


def test_comment_text_is_escaped(ergogen_dir):
    r = body(ergogen_dir, comments=['say "hi" \\ there'])
    assert r["ok"], r
    assert r["text"].count('(comment 1 "say \\"hi\\" \\\\ there")') == 1


@pytest.mark.parametrize(
    "custom, message",
    [
        ({"thicknes": 1.6}, 'unexpected key "thicknes"'),
        ({"paper": "A6"}, "paper must be one of"),
        ({"thickness": 0}, "thickness must be"),
        ({"thickness": "1.6"}, "thickness must be"),
        ({"thickness": 11}, "thickness must be"),
        ({"date": "2026/01/01"}, "date must be"),
        ({"date": "2026-02-31"}, "date must be"),
        ({"date": "2026-13-01"}, "date must be"),
        ({"date": 20260101}, "date must be"),
        ({"comments": "text"}, "comments must be an array"),
        ({"comments": ["x"] * 10}, "comments must be an array"),
        ({"comments": [""]}, "comments must be an array"),
        ({"comments": ["a\nb"]}, "comments must be an array"),
        ({"comments": [5]}, "comments must be an array"),
        ({"toString": 1}, 'unexpected key "toString"'),
        ({"__proto__x": 1, "paper": "A4"}, 'unexpected key "__proto__x"'),
    ],
)
def test_bad_params_fail_with_a_clear_message(ergogen_dir, custom, message):
    r = body(ergogen_dir, **custom)
    assert r["ok"] is False
    assert message in r["error"]
    assert "pcbs.test_board.params" in r["error"]


def test_custom_must_be_an_object(ergogen_dir):
    payload = dict(PARAMS, custom=["x"])
    r = run_harness(ergogen_dir, str(TEMPLATE), "body", payload)
    assert r["ok"] is False
    assert "must be an object" in r["error"]


def test_title_block_text_is_escaped(ergogen_dir):
    payload = dict(PARAMS, name='a"b', author='x\\y"z', version=7)
    r = run_harness(ergogen_dir, str(TEMPLATE), "body", payload)
    assert r["ok"], r
    assert '(title "a\\"b")' in r["text"]
    assert '(company "x\\\\y\\"z")' in r["text"]
    assert '(rev "7")' in r["text"]


def test_null_custom_matches_stock(ergogen_dir):
    payload = dict(PARAMS, custom=None)
    mine = run_harness(ergogen_dir, str(TEMPLATE), "body", payload)
    stock = run_harness(ergogen_dir, "stock", "body", payload)
    assert DATE.sub("(date)", mine["text"]) == DATE.sub("(date)", stock["text"])


def test_body_does_not_change_its_params(ergogen_dir):
    r = body(ergogen_dir, comments=["one"], paper="A4")
    assert r["ok"], r
    assert r["unchanged"] is True


def test_several_unknown_keys_are_all_named(ergogen_dir):
    r = body(ergogen_dir, one=1, two=2)
    assert r["ok"] is False
    assert '"one", "two"' in r["error"]
