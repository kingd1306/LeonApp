#!/usr/bin/env python3
"""
Tải số liệu bối cảnh từ UNICEF SDMX Data Warehouse.

CHẠY LÚC SOẠN NỘI DUNG, KHÔNG PHẢI LÚC CHẠY APP.
Dữ liệu cập nhật khoảng 1 lần/năm → tải về, commit vào git, chạy lại mỗi năm.

Phạm vi địa lý:
  - Mặc định lấy cả ba mức: TOÀN CẦU → KHU VỰC (Đông Á & TBD) → VIỆT NAM.
    Có số toàn cầu bên cạnh thì câu trấn an mạnh hơn hẳn: khó khăn khi nuôi con
    là chuyện chung của mọi bà mẹ, không phải "Việt Nam kém".
  - CHỈ tiêm chủng mới giới hạn ở Việt Nam, vì lịch tiêm là chuyện quốc gia.

Cố ý KHÔNG lấy các chỉ số tử vong (CME_MRM0, CME_SBR, CME_TMM0).
Đưa tỉ suất tử vong sơ sinh trước mắt bố mẹ có con vài ngày tuổi là gây hoảng
loạn mà không có giá trị cá nhân nào.

Giấy phép: dữ liệu UNICEF Data Warehouse theo CC BY 3.0 IGO.
Mỗi chỗ hiển thị số BẮT BUỘC ghi nguồn + năm + link giấy phép.
KHÔNG dùng tên hay logo UNICEF theo cách gợi ý họ bảo trợ app.

Dùng:
    python3 -I tools/fetch_unicef_stats.py
"""

from __future__ import annotations   # để chạy được cả trên Python 3.9 của macOS

import csv
import io
import json
import urllib.request
from datetime import date
from pathlib import Path

BASE = ("https://sdmx.data.unicef.org/ws/public/sdmxapi/rest"
        "/data/UNICEF,GLOBAL_DATAFLOW,1.0")
OUT = Path(__file__).resolve().parent.parent / "corpus" / "reference"

GLOBAL, REGION, VIETNAM = "WORLD_UNICEF", "UNICEF_EAP", "VNM"

AREA_LABELS = {
    GLOBAL: "Toàn cầu",
    REGION: "Đông Á và Thái Bình Dương",
    VIETNAM: "Việt Nam",
}

# (mã, nhãn tiếng Việt, các vùng cần lấy)
WORLDWIDE = (GLOBAL, REGION, VIETNAM)
VN_ONLY = (VIETNAM,)

INDICATORS = [
    ("NT_BF_EIBF",    "Bú mẹ trong 1 giờ đầu sau sinh",        WORLDWIDE),
    ("NT_BF_EXBF",    "Bú mẹ hoàn toàn trong 6 tháng đầu",     WORLDWIDE),
    ("NT_BF_EXBF_2D", "Bú mẹ hoàn toàn 2 ngày đầu sau sinh",   WORLDWIDE),
    ("NT_BF_MIXMF",   "Trẻ 0–5 tháng bú hỗn hợp sữa công thức", WORLDWIDE),
    ("NT_BW_LBW",     "Trẻ nhẹ cân lúc sinh (dưới 2500g)",     WORLDWIDE),
    ("MNCH_CSEC",     "Tỉ lệ sinh mổ",                         WORLDWIDE),
    ("MNCH_INSTDEL",  "Sinh tại cơ sở y tế",                   WORLDWIDE),
    # Tiêm chủng — CHỈ Việt Nam, vì lịch tiêm là chuyện quốc gia
    ("IM_BCG",        "Tiêm vắc-xin lao (BCG)",                VN_ONLY),
    ("IM_HEPBB",      "Viêm gan B mũi sơ sinh trong 24 giờ đầu", VN_ONLY),
]


def fetch(indicator: str, area: str) -> list[dict]:
    url = (f"{BASE}/{area}.{indicator}._T._T._T/"
           f"?startPeriod=2015&format=csv")
    req = urllib.request.Request(
        url, headers={"User-Agent": "context-stats-tool/1.0"}
    )
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            body = r.read().decode("utf-8")
    except Exception as exc:
        print(f"    ! {area}/{indicator}: {exc}")
        return []

    if not body.lstrip().startswith("REF_AREA"):
        return []
    return list(csv.DictReader(io.StringIO(body)))


def latest(rows: list[dict]) -> dict | None:
    """Bản ghi mới nhất; bỏ dòng thiếu giá trị hoặc thiếu năm."""
    usable = []
    for row in rows:
        try:
            usable.append((int(row["TIME_PERIOD"]), float(row["OBS_VALUE"]), row))
        except (ValueError, TypeError, KeyError):
            continue
    if not usable:
        return None
    year, value, row = max(usable, key=lambda t: t[0])
    return {
        "year": year,
        "value": round(value, 1),
        "unit": row.get("UNIT_MEASURE") or None,
        "source": row.get("DATA_SOURCE") or None,
    }


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    result = {}

    for code, label_vi, areas in INDICATORS:
        print(f"{code} — {label_vi}")
        entry = {"label_vi": label_vi, "areas": {}}
        for area in areas:
            point = latest(fetch(code, area))
            if point is None:
                print(f"    {AREA_LABELS[area]:28s} (không có dữ liệu)")
                continue
            entry["areas"][area] = point | {"area_label_vi": AREA_LABELS[area]}
            print(f"    {AREA_LABELS[area]:28s} {point['value']}% ({point['year']})")
        if entry["areas"]:
            result[code] = entry

    payload = {
        "_about": (
            "Số liệu bối cảnh để TRẤN AN, không phải để đánh giá một em bé cụ thể. "
            "Chỉ dùng trong corpus/timeline và chân trang bài về bú mẹ. "
            "KHÔNG dùng trong nhật ký và theo dõi tăng trưởng."
        ),
        "_source": "UNICEF Data Warehouse (SDMX)",
        "_license": "CC BY 3.0 IGO — https://creativecommons.org/licenses/by/3.0/igo/",
        "_attribution_required": (
            "Nguồn: UNICEF Data Warehouse, {year}. Giấy phép CC BY 3.0 IGO."
        ),
        "_fetched_at": date.today().isoformat(),
        "indicators": result,
    }

    path = OUT / "context-stats.json"
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2),
                    encoding="utf-8")
    print(f"\nXong → {path}  ({len(result)}/{len(INDICATORS)} chỉ số)")


if __name__ == "__main__":
    main()
