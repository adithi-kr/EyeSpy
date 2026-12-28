import csv
import sys

import cv2

import evaluate
import ocr


def test_score_counts_repeated_words():
    assert evaluate.score("Take two, take three", "TAKE two tablets") == (2, 4, 3)


def test_labels_from_text_files(tmp_path):
    for name in ("a.jpg", "b.png", "no-text.jpg", "notes.md"):
        (tmp_path / name).write_bytes(b"")
    (tmp_path / "a.gt.txt").write_text("EXIT")
    (tmp_path / "b.gt.txt").write_text("PUSH")
    assert [(r["file"], r["text"]) for r in evaluate.read_labels(tmp_path)] == [("a.jpg", "EXIT"), ("b.png", "PUSH")]


def test_report(tmp_path, page, monkeypatch, capsys):
    cv2.imwrite(str(tmp_path / "a.png"), page)
    cv2.imwrite(str(tmp_path / "b.png"), page)
    (tmp_path / "labels.csv").write_text(
        "file,kind,text\na.png,sign,EXIT\nb.png,<b>label</b>,one two\nmissing.png,sign,x\n")
    monkeypatch.setattr(ocr, "read_with_tesseract", lambda _frame: ocr.Reading("exit one", 90, 2))
    monkeypatch.setattr(sys, "argv", ["evaluate.py", str(tmp_path)])
    evaluate.main()

    assert "Skipped missing.png" in capsys.readouterr().out
    with open(tmp_path / "results.csv", encoding="utf-8") as f:
        assert [(r["correct"], r["expected"], r["read"]) for r in csv.DictReader(f)] == [
            ("1", "1", "2"), ("1", "2", "2")]
    report = (tmp_path / "report.html").read_text(encoding="utf-8")
    assert "67%" in report and "<b>label" not in report
