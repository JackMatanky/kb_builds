from pathlib import Path

import export_step
import pytest  # ty: ignore[import-not-found]


def test_plain_board_does_not_need_freecad(tmp_path, monkeypatch):
    (tmp_path / "pcbs").mkdir()
    (tmp_path / "pcbs/board.kicad_pcb").touch()
    calls = []

    def run(args, **_kwargs):
        calls.append(args)
        Path(args[args.index("-o") + 1]).write_text("ISO-10303-21;\n")

    monkeypatch.setattr(export_step.subprocess, "run", run)
    export_step.export(tmp_path)
    assert len(calls) == 1
    assert calls[0][0] == "kicad-cli"
    assert "--subst-models" not in calls[0]
    assert (tmp_path / "models/board.step").is_file()
    assert (tmp_path / "models/board.step.log").is_file()


def test_stale_manifest_fails_before_export(tmp_path, monkeypatch):
    (tmp_path / "pcbs").mkdir()
    (tmp_path / "pcbs/board.kicad_pcb").touch()
    (tmp_path / "models").mkdir()
    manifest = tmp_path / "models/manifest.json"
    manifest.write_text('{"pcb_sha256":"wrong"}')

    def unexpected(*_args, **_kwargs):
        pytest.fail("stale manifest reached an exporter")

    monkeypatch.setattr(export_step.subprocess, "run", unexpected)
    with pytest.raises(ValueError, match="manifest does not match"):
        export_step.export(tmp_path)


def test_cut_board_exports_without_a_preview(tmp_path, monkeypatch):
    pcb = tmp_path / "pcbs/board.kicad_pcb"
    pcb.parent.mkdir()
    pcb.touch()
    caps = tmp_path / "models"
    caps.mkdir()
    digest = export_step.sha256_file(pcb)
    (caps / "manifest.json").write_text(
        f'{{"pcb_sha256":"{digest}","cuts":{{"S23":{{}}}}}}'
    )
    calls = []

    def run(args, **_kwargs):
        calls.append(args)
        Path(args[args.index("-o") + 1]).write_text("ISO-10303-21;\n")

    monkeypatch.setattr(export_step.subprocess, "run", run)
    monkeypatch.setattr(export_step, "prepare", lambda *_args: {})
    monkeypatch.setattr(export_step, "freecad", lambda *_args: {})
    export_step.export(tmp_path)
    assert len(calls) == 1
    assert calls[0][-1] == str(pcb)
    assert "--subst-models" in calls[0]
    assert list(tmp_path.rglob("*.kicad_pcb")) == [pcb]
