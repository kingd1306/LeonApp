#!/usr/bin/env python3
"""
Tải số liệu "vì sao phải tiêm" cho từng bệnh trong lịch tiêm chủng.

CHẠY LÚC SOẠN NỘI DUNG, KHÔNG PHẢI LÚC CHẠY APP.

Hai nguồn, hai vai khác nhau:

  WHO GHO      — số ca mắc được báo cáo tại Việt Nam, chuỗi dài từ thập niên
                 1970. Đây là phần "trước khi có vắc-xin / bây giờ".
  UNICEF SDMX  — tỉ lệ trẻ Việt Nam được tiêm, cập nhật tới năm gần nhất.
                 Đây là phần "nhà người ta có tiêm không".

⚠️ VÌ SAO PHẢI CÓ BỐI CẢNH LỊCH SỬ, KHÔNG ĐƯỢC CHỈ ĐƯA SỐ HIỆN TẠI

Phần lớn bệnh trong danh sách này nay gần như không còn ca nào — CHÍNH VÌ
đã tiêm chủng. Hiện mỗi con số "2 ca trong năm ngoái" mà không nói gì thêm
thì nó trở thành lý lẽ CHỐNG tiêm chủng, không phải ủng hộ.

Sởi ở Việt Nam là ví dụ rõ nhất và nó nằm ngay trong dữ liệu này: 26.975 ca
năm 1974, xuống 23 ca năm 2022, rồi 7.854 ca năm 2024 và 11.567 ca năm 2025.
Nên mọi chỗ hiển thị đều phải có đủ ba mốc: đỉnh trước tiêm chủng · mức thấp
nhất đạt được · năm gần nhất.

⚠️ GIẤY PHÉP — CHƯA GIẢI QUYẾT XONG

  UNICEF Data Warehouse : CC BY 3.0 IGO — dùng thương mại được.
  WHO GHO               : WHO công bố dữ liệu theo CC BY-NC-SA 3.0 IGO ở
                          nhiều nơi. NC = KHÔNG dùng thương mại.

Nếu Leon App gắn affiliate thì phần số ca mắc lấy từ WHO rơi vào đúng vấn đề
đã gặp với chuẩn tăng trưởng WHO. Phải xin phép WHO hoặc bỏ phần này trước
khi thương mại hóa. Xem docs/nguon-noi-dung.md §9.

Dùng:
    python3 -I tools/fetch_vaccine_impact.py
"""

from __future__ import annotations

import csv
import io
import json
import urllib.parse
import urllib.request
from datetime import date
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "corpus" / "reference"

GHO = "https://ghoapi.azureedge.net/api/"
SDMX = ("https://sdmx.data.unicef.org/ws/public/sdmxapi/rest"
        "/data/UNICEF,GLOBAL_DATAFLOW,1.0")
UA = {"User-Agent": "vaccine-impact-tool/1.0"}

# Bệnh → (mã chỉ số WHO GHO, tên tiếng Việt, vắc-xin nào phòng)
DISEASES = [
    ("measles",     "WHS3_62", "Sởi",                        ["measles-1", "mr"]),
    ("rubella",     "WHS3_57", "Rubella",                    ["mr"]),
    ("crs",         "WHS3_55", "Hội chứng rubella bẩm sinh", ["mr"]),
    ("diphtheria",  "WHS3_41", "Bạch hầu",                   ["dpt-vgb-hib-1", "dpt-vgb-hib-2", "dpt-vgb-hib-3", "dpt-booster"]),
    ("pertussis",   "WHS3_43", "Ho gà",                      ["dpt-vgb-hib-1", "dpt-vgb-hib-2", "dpt-vgb-hib-3", "dpt-booster"]),
    ("tetanus",     "WHS3_46", "Uốn ván",                    ["dpt-vgb-hib-1", "dpt-vgb-hib-2", "dpt-vgb-hib-3", "dpt-booster"]),
    ("tetanus_neo", "WHS3_56", "Uốn ván sơ sinh",            ["dpt-vgb-hib-1"]),
    ("polio",       "WHS3_49", "Bại liệt",                   ["opv-1", "opv-2", "opv-3", "ipv-1", "ipv-2"]),
    ("je",          "WHS3_42", "Viêm não Nhật Bản",          ["je-1", "je-2", "je-3"]),
    ("tb",          "WHS3_522", "Lao",                       ["bcg"]),
]

# Tỉ lệ tiêm ở Việt Nam. Chỉ lấy mã đã kiểm là có dữ liệu thật —
# PCV, Rota và viêm não Nhật Bản KHÔNG có chuỗi nào cho Việt Nam, và sự
# vắng mặt đó cũng là thông tin: PCV và Rota mới vào TCMR từ 2026.
COVERAGE = [
    ("IM_BCG",    "Tiêm lao (BCG)",                          ["bcg"]),
    ("IM_HEPBB",  "Viêm gan B mũi sơ sinh trong 24 giờ đầu", ["hepb-birth"]),
    ("IM_DTP1",   "Bạch hầu–ho gà–uốn ván mũi 1",            ["dpt-vgb-hib-1"]),
    ("IM_DTP3",   "Bạch hầu–ho gà–uốn ván đủ 3 mũi",         ["dpt-vgb-hib-3"]),
    ("IM_HIB3",   "Hib đủ 3 mũi",                            ["dpt-vgb-hib-3"]),
    ("IM_HEPB3",  "Viêm gan B đủ 3 mũi",                     ["dpt-vgb-hib-3"]),
    ("IM_IPV1",   "Bại liệt tiêm mũi 1",                     ["ipv-1"]),
    ("IM_MCV1",   "Sởi mũi 1",                               ["measles-1"]),
    ("IM_MCV2",   "Sởi mũi 2",                               ["mr"]),
]


def _gho(code: str) -> list[tuple[int, float]]:
    q = urllib.parse.urlencode(
        {"$filter": "SpatialDim eq 'VNM'", "$select": "TimeDim,NumericValue"}
    )
    try:
        req = urllib.request.Request(f"{GHO}{code}?{q}", headers=UA)
        raw = json.loads(urllib.request.urlopen(req, timeout=90).read().decode())
    except Exception as exc:
        print(f"    ! {code}: {exc}")
        return []
    rows = [
        (int(r["TimeDim"]), float(r["NumericValue"]))
        for r in raw.get("value", [])
        if r.get("NumericValue") is not None and r.get("TimeDim")
    ]
    return sorted(rows)


def _sdmx(code: str) -> dict | None:
    url = f"{SDMX}/VNM.{code}._T._T._T/?startPeriod=2015&format=csv"
    try:
        req = urllib.request.Request(url, headers=UA)
        body = urllib.request.urlopen(req, timeout=90).read().decode("utf-8")
    except Exception as exc:
        print(f"    ! {code}: {exc}")
        return None
    if not body.lstrip().startswith("REF_AREA"):
        return None
    best = None
    for row in csv.DictReader(io.StringIO(body)):
        try:
            year, value = int(row["TIME_PERIOD"]), float(row["OBS_VALUE"])
        except (ValueError, TypeError, KeyError):
            continue
        if best is None or year > best[0]:
            best = (year, value)
    return {"year": best[0], "percent": round(best[1], 1)} if best else None


def _shape(series: list[tuple[int, float]]) -> dict | None:
    """Ba mốc bắt buộc. Thiếu một mốc là con số bị hiểu sai."""
    if len(series) < 3:
        return None
    peak_year, peak = max(series, key=lambda t: t[1])
    # Mức thấp nhất chỉ tính từ sau năm đạt đỉnh — trước đó là giai đoạn
    # chưa báo cáo đầy đủ, không phải giai đoạn ít bệnh.
    sau_dinh = [t for t in series if t[0] > peak_year] or series
    low_year, low = min(sau_dinh, key=lambda t: t[1])
    last_year, last = series[-1]
    return {
        "dinh": {"year": peak_year, "cases": int(peak)},
        "thap_nhat": {"year": low_year, "cases": int(low)},
        "gan_nhat": {"year": last_year, "cases": int(last)},
        "nam_dau_co_so_lieu": series[0][0],
        "chuoi": [[y, int(v)] for y, v in series],
    }


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)

    print("Số ca mắc tại Việt Nam — WHO GHO")
    diseases = {}
    for key, code, name_vi, vaccines in DISEASES:
        shaped = _shape(_gho(code))
        if shaped is None:
            print(f"    {name_vi:26} (không đủ dữ liệu)")
            continue
        diseases[key] = {
            "name_vi": name_vi, "gho_indicator": code,
            "vaccine_ids": vaccines, **shaped,
        }
        d, t, g = shaped["dinh"], shaped["thap_nhat"], shaped["gan_nhat"]
        print(f"    {name_vi:26} đỉnh {d['cases']:>7,} ({d['year']}) → "
              f"thấp nhất {t['cases']:>6,} ({t['year']}) → {g['cases']:>6,} ({g['year']})")

    print("\nTỉ lệ tiêm ở Việt Nam — UNICEF SDMX")
    coverage = {}
    for code, label_vi, vaccines in COVERAGE:
        point = _sdmx(code)
        if point is None:
            print(f"    {label_vi:42} (không có dữ liệu)")
            continue
        coverage[code] = {"label_vi": label_vi, "vaccine_ids": vaccines, **point}
        print(f"    {label_vi:42} {point['percent']}% ({point['year']})")

    payload = {
        "_about": (
            "Số liệu trả lời câu 'có cần tiêm không'. KHÔNG dùng để đánh giá "
            "một em bé cụ thể và KHÔNG bao giờ hiện số ca mắc mà thiếu bối "
            "cảnh lịch sử — xem _quy_tac_hien_thi."
        ),
        "_quy_tac_hien_thi": [
            "Luôn hiện đủ ba mốc: đỉnh trước tiêm chủng · mức thấp nhất đạt "
            "được · năm gần nhất. Chỉ hiện năm gần nhất là biến dữ liệu thành "
            "lý lẽ chống tiêm chủng, vì nhiều bệnh nay gần như không còn ca "
            "nào CHÍNH VÌ đã tiêm.",
            "Không so sánh số ca giữa các bệnh với nhau — mức độ báo cáo khác "
            "nhau rất nhiều giữa các bệnh và các thời kỳ.",
            "Ghi rõ đây là số ca ĐƯỢC BÁO CÁO, không phải số ca thật.",
            "Không dùng số liệu này để dọa. Câu dẫn là 'bệnh này từng phổ "
            "biến thế nào và vì sao giờ hiếm', không phải 'con bạn có thể chết'.",
        ],
        "_sources": {
            "cases": {
                "name": "WHO Global Health Observatory",
                "url": "https://www.who.int/data/gho",
                "license": "CC BY-NC-SA 3.0 IGO (cần kiểm lại)",
                "⚠️": "NC = không dùng thương mại. Nếu app gắn affiliate thì "
                      "phải xin phép WHO hoặc bỏ phần số ca mắc. Cùng vấn đề "
                      "với chuẩn tăng trưởng WHO — xem docs/nguon-noi-dung.md §9.",
            },
            "coverage": {
                "name": "UNICEF Data Warehouse (SDMX)",
                "url": "https://data.unicef.org/",
                "license": "CC BY 3.0 IGO",
                "attribution_required": "Nguồn: UNICEF Data Warehouse, {year}. "
                                        "Giấy phép CC BY 3.0 IGO.",
            },
        },
        "_khong_co_du_lieu": [
            "Viêm gan B, Hib, phế cầu, rota — WHO GHO không có chuỗi số ca "
            "mắc cho Việt Nam.",
            "Tỉ lệ tiêm phế cầu, rota và viêm não Nhật Bản — UNICEF không có "
            "chuỗi cho Việt Nam. Phế cầu và rota mới vào TCMR từ 2026.",
        ],
        "_fetched_at": date.today().isoformat(),
        "diseases": diseases,
        "coverage": coverage,
    }

    path = OUT / "vaccine-impact.json"
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2),
                    encoding="utf-8")
    print(f"\nXong → {path}  ({len(diseases)} bệnh, {len(coverage)} chỉ số tiêm)")


if __name__ == "__main__":
    main()
