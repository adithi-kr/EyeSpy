"""Measure how well EYESPY reads text, on your own photos.

1. Put photos in a folder, with a labels.csv that has the exact text in each:

       file,kind,text
       exit.jpg,sign,EXIT
       medicine.jpg,label,Take two tablets daily

   `kind` is any group you want compared, such as sign, label or page.

2. Run:  python evaluate.py path/to/folder             (Tesseract only, free)
         python evaluate.py path/to/folder --gemini    (as the app does it; uses your quota)

Prints the results and saves results.csv and report.html in the same folder.

A folder without labels.csv works too, if each picture NAME.jpg has its text in
NAME.gt.txt.

Words found: how many of the words in the photo were read.
Words right: how many of the words read out are really in the photo.
"""

from __future__ import annotations

import argparse
import csv
import html
import re
import statistics
import time
from collections import Counter, defaultdict
from pathlib import Path

import cv2

import ocr
from errors import VisionError


def words(text: str) -> list[str]:
    return re.findall(r"[^\W_]+", text.lower())


def score(expected: str, got: str) -> tuple[int, int, int]:
    """Correct words, words that should be there, words that were read out."""
    want, have = Counter(words(expected)), Counter(words(got))
    return sum((want & have).values()), sum(want.values()), sum(have.values())


def summarize(rows: list[dict]) -> dict:
    correct = sum(r["correct"] for r in rows)
    seconds = sorted(r["seconds"] for r in rows)
    return {
        "photos": len(rows),
        "found": 100 * correct / max(1, sum(r["expected"] for r in rows)),
        "right": 100 * correct / max(1, sum(r["read"] for r in rows)),
        "median": statistics.median(seconds),
        "slowest": seconds[-1],
    }


def write_report(path: Path, groups: dict[str, dict]):
    def bar(percent):
        return (f'<div class="track"><div style="width:{percent:.0f}%"></div></div> {percent:.0f}%')

    body = "".join(
        f"<tr><td>{html.escape(name)}</td><td>{s['photos']}</td><td>{bar(s['found'])}</td>"
        f"<td>{bar(s['right'])}</td><td>{s['median']:.1f} s</td><td>{s['slowest']:.1f} s</td></tr>"
        for name, s in groups.items()
    )
    path.write_text(
        f"""<!doctype html><html lang="en"><meta charset="utf-8"><title>EYESPY reading test</title>
<style>body{{font:16px system-ui;max-width:900px;margin:40px auto;padding:0 16px;color:#16262b}}
table{{border-collapse:collapse;width:100%}}td,th{{text-align:left;padding:10px;border-bottom:1px solid #ddd}}
.track{{display:inline-block;width:120px;height:10px;background:#e4edf0;border-radius:4px;overflow:hidden}}
.track div{{height:100%;background:#1f6f8b}}</style>
<h1>EYESPY reading test</h1><table><tr><th>Kind</th><th>Photos</th><th>Words found</th>
<th>Words right</th><th>Typical time</th><th>Slowest</th></tr>{body}</table></html>""",
        encoding="utf-8",
    )


def read_labels(folder: Path) -> list[dict]:
    """labels.csv, or else public test sets that keep each text in NAME.gt.txt."""
    if (folder / "labels.csv").exists():
        with open(folder / "labels.csv", newline="", encoding="utf-8-sig") as f:
            return list(csv.DictReader(f))
    return [
        {"file": image.name, "kind": folder.name,
         "text": (folder / f"{image.stem}.gt.txt").read_text(encoding="utf-8")}
        for image in sorted(folder.iterdir())
        if image.suffix in (".jpg", ".png") and (folder / f"{image.stem}.gt.txt").exists()
    ]


def main() -> None:
    parser = argparse.ArgumentParser(description="Measure EYESPY's text reading")
    parser.add_argument("folder", type=Path)
    parser.add_argument("--gemini", action="store_true", help="read exactly as the app does")
    args = parser.parse_args()

    labels = read_labels(args.folder)

    rows = []
    for label in labels:
        frame = cv2.imread(str(args.folder / label["file"]))
        if frame is None:
            print(f"Skipped {label['file']}: can't open it")
            continue
        # The web app sends pictures of up to 1920 pixels on the longest side
        scale = 1920 / max(frame.shape[:2])
        if scale < 1:
            frame = cv2.resize(frame, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)

        started = time.monotonic()
        try:
            got = ocr.read_text(frame)[0] if args.gemini else ocr.read_with_tesseract(frame).text
        except VisionError as error:
            print(f"Stopped at {label['file']}: {error.message}")
            break
        correct, expected, read = score(label["text"], "" if got == ocr.NO_TEXT else got)
        rows.append({
            "file": label["file"], "kind": label.get("kind") or "photo", "correct": correct,
            "expected": expected, "read": read, "seconds": round(time.monotonic() - started, 2),
            "read_text": got,
        })

    if not rows:
        raise SystemExit("No photos were tested.")

    kinds = defaultdict(list)
    for row in rows:
        kinds[row["kind"]].append(row)
    groups = {kind: summarize(r) for kind, r in sorted(kinds.items())}
    groups["all photos"] = summarize(rows)

    print(f"{'':<14}{'photos':>7}{'found':>8}{'right':>8}{'typical':>9}{'slowest':>9}")
    for name, s in groups.items():
        print(f"{name:<14}{s['photos']:>7}{s['found']:>7.0f}%{s['right']:>7.0f}%"
              f"{s['median']:>8.1f}s{s['slowest']:>8.1f}s")

    with open(args.folder / "results.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    write_report(args.folder / "report.html", groups)


if __name__ == "__main__":
    main()
