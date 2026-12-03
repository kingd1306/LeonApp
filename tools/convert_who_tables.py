#!/usr/bin/env python3
"""
Chuyển bảng WHO Child Growth Standards (Expanded tables, theo từng NGÀY)
sang JSON gọn cho Leon App.

CHẠY MỘT LẦN, OFFLINE. Kết quả commit vào repo.

Chỉ dùng thư viện chuẩn: .xlsx là file zip chứa XML, không cần openpyxl/pandas.
Runtime của app cũng chỉ cần `math` để tính z-score:

    z = ((x / M) ** L - 1) / (L * S)
    percentile = 0.5 * (1 + math.erf(z / sqrt(2))) * 100

Nguồn: WHO Child Growth Standards (2006), bảng "Expanded tables" theo ngày tuổi
(0–1856 ngày). BẮT BUỘC ghi credit "WHO Child Growth Standards (2006)" ở mọi chỗ
hiển thị, và không gây ấn tượng WHO bảo trợ app.

⚠️ GIẤY PHÉP: trang who.int/tools/child-growth-standards không ghi giấy phép cụ
thể, nên rơi về chính sách chung của WHO: "Permission is required for commercial
uses". Nếu Leon App thương mại hóa, phải gửi permissions form cho WHO. Tham số
LMS là dữ kiện khoa học; code tính và biểu đồ do ta tự viết.

Dùng:
    python3 -I tools/convert_who_tables.py
"""

from __future__ import annotations

import json
import re
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "vendor" / "baby-growth-chart" / "data"
OUT = ROOT / "corpus" / "reference"

MAX_DAY = 90          # 0–1 tháng là trọng tâm; lấy dư tới 90 ngày
KEEP_PERCENTILES = ["P3", "P15", "P50", "P85", "P97"]

FILES = [
    ("wfa-boys-percentiles-expanded-tables.xlsx",  "who-weight-boys.json",  "weight",  "kg"),
    ("wfa-girls-percentiles-expanded-tables.xlsx", "who-weight-girls.json", "weight",  "kg"),
    ("lhfa-boys-percentiles-expanded-tables.xlsx", "who-length-boys.json",  "length",  "cm"),
    ("lhfa-girls-percentiles-expanded-tables.xlsx","who-length-girls.json", "length",  "cm"),
    ("hcfa-boys-percentiles-expanded-tables.xlsx", "who-hc-boys.json",      "head_circumference", "cm"),
    ("hcfa-girls-percentiles-expanded-tables.xlsx","who-hc-girls.json",     "head_circumference", "cm"),
]


def col_index(ref: str) -> int:
    """'C12' -> 2 (0-based)."""
    letters = re.match(r"([A-Z]+)", ref).group(1)
    n = 0
    for ch in letters:
        n = n * 26 + (ord(ch) - 64)
    return n - 1


def read_sheet(path: Path) -> list[list[str]]:
    """Đọc sheet đầu tiên của .xlsx bằng zipfile + ElementTree."""
    with zipfile.ZipFile(path) as z:
        shared: list[str] = []
        if "xl/sharedStrings.xml" in z.namelist():
            root = ET.fromstring(z.read("xl/sharedStrings.xml"))
            for si in root.findall(f"{NS}si"):
                shared.append("".join(t.text or "" for t in si.iter(f"{NS}t")))

        name = next(n for n in z.namelist()
                    if n.startswith("xl/worksheets/sheet") and n.endswith(".xml"))
        root = ET.fromstring(z.read(name))

        rows: list[list[str]] = []
        for row in root.iter(f"{NS}row"):
            cells: dict[int, str] = {}
            for c in row.findall(f"{NS}c"):
                v = c.find(f"{NS}v")
                if v is None or v.text is None:
                    continue
                text = (shared[int(v.text)] if c.get("t") == "s" and shared
                        else v.text)
                cells[col_index(c.get("r", "A1"))] = text
            if cells:
                rows.append([cells.get(i, "") for i in range(max(cells) + 1)])
        return rows


def convert(src: Path, out: Path, measure: str, unit: str) -> dict:
    rows = read_sheet(src)
    header = [h.strip() for h in rows[0]]

    def find(*names: str) -> int | None:
        low = [h.lower() for h in header]
        for n in names:
            if n.lower() in low:
                return low.index(n.lower())
        return None

    i_day = find("Day", "Age")
    i_l, i_m, i_s = find("L"), find("M"), find("S")
    if None in (i_day, i_l, i_m, i_s):
        raise SystemExit(f"{src.name}: không tìm thấy cột Day/L/M/S — header={header}")

    pcts = {p: find(p) for p in KEEP_PERCENTILES}
    pcts = {p: i for p, i in pcts.items() if i is not None}

    data = []
    for r in rows[1:]:
        try:
            day = int(float(r[i_day]))
        except (ValueError, IndexError):
            continue
        if day > MAX_DAY:
            continue
        entry = {
            "day": day,
            "L": round(float(r[i_l]), 6),
            "M": round(float(r[i_m]), 4),
            "S": round(float(r[i_s]), 6),
        }
        for p, i in pcts.items():
            try:
                entry[p] = round(float(r[i]), 3)
            except (ValueError, IndexError):
                pass
        data.append(entry)

    payload = {
        "_source": "WHO Child Growth Standards (2006) — Expanded tables (theo ngày tuổi)",
        "_attribution_required": "WHO Child Growth Standards (2006)",
        "_license_note": (
            "Trang who.int/tools/child-growth-standards không ghi giấy phép cụ thể "
            "→ áp dụng chính sách chung của WHO: cần xin phép cho mục đích thương mại. "
            "Nếu Leon App thương mại hóa, gửi permissions form cho WHO."
        ),
        "_measure": measure,
        "_unit": unit,
        "_day_range": [0, MAX_DAY],
        "_formula": "z = ((x/M)**L - 1) / (L*S);  percentile = 0.5*(1+erf(z/sqrt(2)))*100",
        "_converted_by": "tools/convert_who_tables.py",
        "data": data,
    }
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    return payload


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    if not SRC.exists():
        raise SystemExit(
            f"Không thấy {SRC}\n"
            "Clone lại: git clone --depth 1 "
            "https://github.com/albertferre/baby-growth-chart.git "
            "vendor/baby-growth-chart"
        )

    for fname, outname, measure, unit in FILES:
        src = SRC / fname
        if not src.exists():
            print(f"  ! thiếu {fname}")
            continue
        p = convert(src, OUT / outname, measure, unit)
        d = p["data"]
        print(f"  {outname:24s} {len(d):3d} ngày  "
              f"day0 L={d[0]['L']} M={d[0]['M']} S={d[0]['S']}  "
              f"({(OUT / outname).stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
