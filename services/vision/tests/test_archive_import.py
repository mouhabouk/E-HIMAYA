"""The folder importer of the trial space (training/archive_import.py): one batch per sub-folder of the archive,
the files of the chosen kind only, nothing sent on a dry run."""

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "training"))

import archive_import as ai  # noqa: E402


def test_one_intervention_per_sub_folder(tmp_path: Path) -> None:
    (tmp_path / "حريق غابة" / "يوم 2").mkdir(parents=True)
    (tmp_path / "حريق غابة" / "a.JPG").write_bytes(b"x")
    (tmp_path / "حريق غابة" / "يوم 2" / "b.png").write_bytes(b"x")
    (tmp_path / "حريق غابة" / "c.mp4").write_bytes(b"x")
    (tmp_path / "فارغ").mkdir()
    (tmp_path / ".cache").mkdir()
    (tmp_path / ".cache" / "d.jpg").write_bytes(b"x")
    found = ai.interventions(tmp_path, "image")
    assert [(name, [f.name for f in files]) for name, files in found] == [("حريق غابة", ["a.JPG", "b.png"])]
    assert [len(files) for _, files in ai.interventions(tmp_path, "video")] == [1]


def test_dry_run_sends_nothing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "تدخل").mkdir()
    (tmp_path / "تدخل" / "a.jpg").write_bytes(b"x")
    monkeypatch.setattr(ai.Api, "_call", lambda *a, **k: pytest.fail("no call on a dry run"))
    args = ["--task", "fire_smoke", "--kind", "image", "--consent", "x", "--dry-run", str(tmp_path)]
    assert ai.main(args) == 0
    assert "1 interventions, 1 files (image)" in capsys.readouterr().out
