"""Extract the 98-feature inventory from research/IMPLEMENTATION_AUDIT.md into JSON.

Output: build/features.json — a list of features with their area, fields and a short status.
Used by chapter 39, Appendix M and the implementation matrix workbook.
"""

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "research" / "IMPLEMENTATION_AUDIT.md"
OUT = ROOT / "build" / "features.json"

SHORT = {
    "Implemented and verified": "Implemented and verified",
    "Implemented but not independently verified": "Implemented but not independently verified",
    "Partially implemented": "Partially implemented",
    "Requires external credentials or configuration": "Requires external credentials or configuration",
    "Planned": "Planned",
    "Not implemented": "Not implemented",
}


def main() -> int:
    text = SRC.read_text(encoding="utf-8")
    features = []
    area = None
    current = None
    for line in text.splitlines():
        if line.startswith("## ") and not line.startswith("## Classification") and not line.startswith("## Summary"):
            area = line[3:].strip()
            continue
        m = re.match(r"^### (F-\d+) (.+)$", line)
        if m:
            current = {"id": m.group(1), "title": m.group(2).strip(), "area": area, "fields": {}}
            features.append(current)
            continue
        if current and line.startswith("| ") and not line.startswith("| Field") and not line.startswith("| ---"):
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if len(cells) >= 2:
                current["fields"][cells[0]] = " | ".join(cells[1:]).strip()
    for f in features:
        raw = f["fields"].get("Status", "")
        m = re.match(r"\*\*(.+?)\*\*\s*(.*)", raw)
        status = m.group(1) if m else raw
        f["status"] = SHORT.get(status, status)
        basis = (m.group(2) if m else "").strip().strip("()")
        f["basis"] = basis
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps(features, indent=1, ensure_ascii=False), encoding="utf-8")
    counts: dict[str, int] = {}
    for f in features:
        counts[f["status"]] = counts.get(f["status"], 0) + 1
    print(len(features), counts)
    areas: dict[str, int] = {}
    for f in features:
        areas[f["area"]] = areas.get(f["area"], 0) + 1
    print(areas)
    return 0


if __name__ == "__main__":
    sys.exit(main())
