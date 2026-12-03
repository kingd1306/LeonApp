# vendor/ — Tài liệu tham khảo

Đây **không phải** mã nguồn của Leon App và **không được import** vào ứng dụng.
Mỗi thư mục con là một repo clone về để tham khảo. Các repo này **bị git bỏ qua**
(xem `.gitignore`) — cần thì clone lại theo lệnh ghi bên dưới.

Khảo sát thực hiện ngày **2026-12-02**. Chi tiết quyết định: xem
`docs/specs/2026-12-02-leon-app-design.md`, mục "Nguồn dữ liệu".

---

## Đang giữ (3)

### `finnberry/` — MIT ✅ **được phép sao chép**
```bash
git clone --depth 1 https://github.com/bckenstler/finnberry.git vendor/finnberry
```
Bản clone mã nguồn mở của Huckleberry (Next.js + Prisma + Postgres).

**Dùng để làm gì:**
- `packages/db/prisma/schema.prisma` → nguồn tham chiếu cho mô hình dữ liệu
  nhật ký bú/ngủ/tã. Dịch gần 1-1 sang SQLAlchemy.
- `packages/schemas/src/{feeding,sleep,diaper}.ts` → vòng đời timer
  (start / switch side / end / log bù sau).
- `apps/web/src/components/tracking/` → nguyên tắc UX ghi nhanh
  (2 chạm, vùng chạm ≥80px, không bắt gõ số).

**Giấy phép MIT phủ toàn bộ repo** → đây là nguồn duy nhất trong đợt khảo sát mà
ta được phép sao chép cấu trúc trực tiếp (vẫn ghi credit).

**Lỗ hổng của họ — ta phải tránh:** không có `created_by`, không có khóa
idempotency cho offline, không soft-delete, không timezone theo bé.

---

### `baby-growth-chart/` — MIT (code) / WHO (dữ liệu) ⚠️
```bash
git clone --depth 1 https://github.com/albertferre/baby-growth-chart.git vendor/baby-growth-chart
```
Ứng dụng tính percentile tăng trưởng WHO 0–5 tuổi.

**Dùng để làm gì:**
- `web/src/utils/percentile.js` và `app.py` → công thức LMS → z-score → percentile.
  Port sang Python thuần (không cần scipy).
- `data/*.xlsx` → **chỉ để đối chiếu**. Đây là 6 file gốc của WHO
  (metadata `docProps/core.xml` ghi `lastModifiedBy: BORGHI, Elaine`, trưởng nhóm
  WHO Growth Standards, tạo 2020-11-10).

⚠️ **Giấy phép MIT chỉ phủ CODE.** Dữ liệu trong `data/` thuộc bản quyền WHO.
Leon App **tải bản chính thức từ who.int**, không lấy qua repo này.

**Bỏ qua:** `web/src/utils/milestones.js` — gần như trống cho tháng đầu
(mốc vận động sớm nhất là "ngồi" ở 6 tháng).

---

### `baby-guide/` — không có LICENSE
```bash
git clone --depth 1 https://github.com/saurabnigam/Baby-Development-Guide-for-New-Parents-.git vendor/baby-guide
```
Giáo trình nuôi dạy con 0–18 tuổi, viết tốt và trích nguồn đầy đủ.

Repo không có file LICENSE (chính họ cũng ghi nhận trong `RED-TEAM-REVIEW.md`
mục C1). Leon App là app cá nhân dùng trong gia đình nên vẫn dùng làm nguyên
liệu — xem §9.1 của đặc tả về phạm vi đã chốt và điều kiện thay đổi.

**Dùng để làm gì — 3 việc chính:**
1. **Dàn ý** — cách chia chủ đề và thứ tự ưu tiên (đặt *ngủ an toàn* và *khóc*
   lên đầu là đúng: đó là hai thứ gây tử vong thật).
2. **Danh mục nguồn gốc** — ~20 link đã kiểm chứng tới AAP / NHS / CDC
   (`03-newborn-0-3-months/README.md`, mục References). Đây là thứ giá trị nhất.
3. **Danh sách cờ đỏ** để đối chiếu với danh sách ta tự xây.

Các module liên quan tới 0–1 tháng: `03-newborn-0-3-months`,
`34-health-and-safety`, `32-daily-routines-by-age`, `16-sleep-and-development`,
`19-common-challenges`, `20-resources-faq`,
`parent-toolkit/infant-diet-charts-and-growth-guide.md`.

---

## Đã xóa sau khảo sát (8)

| Repo | Lý do loại |
|---|---|
| `UNICEFECAR/parenting-app-bebbo-mobile` | Code React Native không dùng được với FastAPI, repo 446MB. **Nội dung thì vẫn dùng** — lấy qua API công khai bằng `tools/fetch_bebbo_reference.py`, không cần giữ repo |
| `langcog/parenting_proj` | Thang đo *thái độ* nuôi dạy con (Likert), không có câu hỏi y khoa. 424MB |
| `BiDAlab/ChildCIdb_v1` | Repo không chứa dữ liệu. Trẻ 18 tháng–8 tuổi, cử chỉ chạm tablet |
| `SALT-NLP/Parenting_OnlineUsage` | MIT chỉ phủ repo, không phủ nội dung Reddit. Chỉ 4,6% liên quan 0–1 tháng |
| `ericpgreen/WHO-growth-charts` | Không LICENSE, dữ liệu chỉ theo tháng, thiếu vòng đầu, 4/6 CSV hỏng |
| `carriedaymont/gradual-who-cdc` | MIT sạch nhưng thiếu vòng đầu, 21.8MB cho 0–20 tuổi, nguồn phái sinh từng có lỗi |
| `D-score/childdevdata` | CC BY 4.0 sạch nhưng không có dữ liệu nhân trắc, chỉ milestone nghiên cứu |
| `cs-util-com/BabyStepsJs` | GPL-3.0, bỏ hoang từ 2024-12. Chỉ lấy danh sách 18 chủ đề mốc 0–5 tuần |

---

## Nguồn dữ liệu chính thức (tải trực tiếp, không qua repo)

### WHO Child Growth Standards — **Expanded tables**
https://www.who.int/tools/child-growth-standards/standards

⚠️ Phải lấy bản **"Expanded tables"** (theo từng NGÀY, 0–1856 ngày), **không phải**
bảng "by month". Bảng theo tháng chỉ cho 2 điểm dữ liệu trong cả giai đoạn
0–1 tháng → vô dụng với Leon App.

6 file cần tải vào `vendor/who-raw/` (kèm ghi chú ngày tải):
- `wfa-boys-percentiles-expanded-tables.xlsx` / `wfa-girls-...` (cân nặng theo tuổi)
- `lhfa-boys-percentiles-expanded-tables.xlsx` / `lhfa-girls-...` (chiều dài theo tuổi)
- `hcfa-boys-percentiles-expanded-tables.xlsx` / `hcfa-girls-...` (vòng đầu theo tuổi)

Mỗi file có sẵn cột `L, M, S` + các percentile, 1857 dòng (ngày 0→1856).

**Giấy phép:** nội dung WHO thường theo CC BY-NC-SA 3.0 IGO. Leon App miễn phí
nên phù hợp, nhưng **bắt buộc ghi credit "WHO Child Growth Standards (2006)"**
trong app và không được tạo ấn tượng WHO bảo trợ.

### Nguồn nội dung cho corpus
| Nguồn | Giấy phép | Dùng cho |
|---|---|---|
| NHS Start for Life / "Is my baby ill?" | **Open Government Licence v3** (rất thoáng, chỉ cần ghi nguồn) | Khung câu hỏi phụ huynh + phân loại mức độ khẩn. **Nguồn tốt nhất** |
| CDC "Learn the Signs. Act Early." | Public domain (tài liệu chính phủ Mỹ) | Mốc phát triển. Lưu ý: mốc chuẩn hóa sớm nhất là **2 tháng** → phần 0–1 tháng phải tự biên soạn |
| AAP / HealthyChildren.org | Bản quyền AAP — **chỉ trích dẫn + link**, không sao chép | Ngủ an toàn, khóc (PURPLE), vitamin D |
| WHO / UNICEF (văn bản chính thức) | CC BY-NC-SA 3.0 IGO | Nuôi con bằng sữa mẹ, tăng trưởng |
| Bộ Y tế VN, Viện Dinh dưỡng Quốc gia | Trích dẫn + link | Tiêm chủng, thuật ngữ tiếng Việt, tập quán Việt |
