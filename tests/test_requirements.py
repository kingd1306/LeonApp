"""
Mọi thư viện app dùng khi chạy đều phải được khai trong requirements.txt.

Bài test này sinh ra từ một lỗi thật. `app/core/safety.py` — module nhận
diện dấu hiệu nguy hiểm — import `yaml`, nhưng `pyyaml` lại nằm ở
requirements-dev.txt. Production vẫn chạy, và chạy NHỜ MAY: uvicorn[standard]
kéo theo pyyaml như một extra. Bỏ uvicorn khỏi requirements là `import yaml`
chết ngay lúc nạp module, và MỌI trang trả 500 — kể cả trang không liên quan
gì tới cờ đỏ.

Loại lỗi này không test nào khác bắt được, vì trên máy dev thì
requirements-dev.txt đã cài hết rồi.
"""

from __future__ import annotations

import ast
import sys
from importlib.metadata import packages_distributions
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NGUON = ("app", "api")


def _modules_imported() -> set[str]:
    """Tên module gốc của mọi lệnh import trong app/ và api/."""
    ten: set[str] = set()
    for thu_muc in NGUON:
        for f in (ROOT / thu_muc).rglob("*.py"):
            cay = ast.parse(f.read_text(encoding="utf-8"), filename=str(f))
            for node in ast.walk(cay):
                if isinstance(node, ast.Import):
                    ten.update(a.name.split(".")[0] for a in node.names)
                elif isinstance(node, ast.ImportFrom):
                    if node.level == 0 and node.module:
                        ten.add(node.module.split(".")[0])
    return ten


def _khai_bao() -> set[str]:
    """Tên gói trong requirements.txt, đã bỏ phiên bản và phần extra."""
    out: set[str] = set()
    for dong in (ROOT / "requirements.txt").read_text(encoding="utf-8").splitlines():
        dong = dong.split("#")[0].strip()
        if not dong or dong.startswith("-"):
            continue
        ten = dong.split("==")[0].split(">=")[0].split("[")[0].strip()
        out.add(ten.lower().replace("_", "-"))
    return out


def test_moi_thu_vien_app_dung_deu_co_trong_requirements():
    chuan = set(sys.stdlib_module_names)
    phan_phoi = packages_distributions()
    khai = _khai_bao()

    thieu = {}
    for mod in sorted(_modules_imported()):
        if mod in chuan or mod in ("app", "api", "__future__"):
            continue
        goi = phan_phoi.get(mod)
        if goi is None:
            continue  # không nhận ra thì bỏ qua, không đoán bừa
        if not any(g.lower().replace("_", "-") in khai for g in goi):
            thieu[mod] = goi

    assert not thieu, (
        "Những thư viện này được import khi app chạy nhưng không khai trong "
        f"requirements.txt: {thieu}.\n"
        "Nằm ở requirements-dev.txt là không đủ — Vercel chỉ cài requirements.txt."
    )


def test_khong_khai_thua_vao_goi_hang_production():
    """alembic chỉ dùng lúc đổi cấu trúc bảng, chạy tay từ máy mình. Để nó
    trong requirements.txt là nhét thêm cả Mako vào gói hàm serverless mà
    không dòng code nào gọi tới."""
    assert "alembic" not in _khai_bao()
    assert "pytest" not in _khai_bao()
