# Việc còn lại

Cập nhật 2026-12-04, sau pha 6 (tiêm chủng).

## Đã xong

| | Nội dung | Bằng chứng |
|---|---|---|
| Pha 0 | Khung FastAPI, hồ sơ bé, link bí mật, đổi mã thu hồi link | `app/main.py`, `app/models.py` |
| Pha 1 | Dòng thời gian theo từng ngày tuổi, 10 bài | `corpus/timeline/` |
| Pha 2 | Nhật ký bú/ngủ/tã + đối chiếu khoảng bình thường theo ngày tuổi | `app/core/journal.py`, `app/queries.py` |
| Pha 3 | Tăng trưởng + percentile WHO theo từng ngày tuổi | `app/core/growth.py`, `corpus/reference/who-*.json` |
| Pha 4 | Hỏi đáp 3 tầng, lớp an toàn chạy trước mọi thứ | `app/core/safety.py`, `app/core/rag.py` |
| Pha 5 | Kho 38 bài kiến thức + trang mục lục | `corpus/knowledge/` |
| Pha 6 | Tiêm chủng 0–24 tháng + nhắc mũi quá hạn | `app/core/vaccination.py` |

Quy mô: **4.294 dòng Python · 2.664 dòng nội dung · 528 test xanh · 19 route.**

---

## 🔴 Chặn việc dùng thật — không làm xong thì không được đưa cho gia đình nào

### 1. Duyệt y khoa

**Chưa có bác sĩ nhi hoặc nữ hộ sinh Việt Nam duyệt bất kỳ dòng nào.**

Mọi bài đang mang nhãn `CHƯA CÓ NGƯỜI DUYỆT` và giao diện hiện nhãn đó cho
người dùng — nên app đang trung thực. Nhưng trung thực không thay thế được
việc duyệt.

Cần duyệt, theo thứ tự ưu tiên:

- [ ] `corpus/reference/red-flags.yaml` — **quan trọng nhất.** Đây là lớp chạy
      trước mọi thứ và là thứ quyết định một bé sốt 38°C có được bảo đi cấp
      cứu hay không.
- [ ] 10 bài `corpus/timeline/` — nội dung mở ra là thấy, nên sai thì sai với
      100% người dùng.
- [ ] 38 bài `corpus/knowledge/`, ưu tiên: `sot-duoi-1-thang`, `vang-da`,
      `ngu-an-toan`, `khi-ban-kiet-suc`, `danh-sach-co-do`, `cham-soc-ron`.
- [ ] `corpus/reference/normal-ranges-by-day.json` — các ngưỡng tã/bú/ngủ.
- [ ] `corpus/reference/vaccination-vn.json` — xác nhận lịch còn đúng sau
      01/7/2026 (xem mục 6 dưới).

Ba chỗ cần người duyệt chú ý đặc biệt vì tôi đã phải tự quyết:

1. **Chăm sóc rốn** — WHO, Nhi TW và Nhi Đồng 1 hướng dẫn khác nhau. Bài hiện
   nói thẳng là có bất đồng và bảo bố mẹ theo nơi sinh. Cần xác nhận đây là
   cách xử lý đúng.
2. **Vitamin D** — bài không đưa liều, chỉ dẫn khuyến cáo NHS và bảo hỏi bác
   sĩ. Cần xác nhận khuyến cáo Việt Nam.
3. **Ngưỡng hạ thân nhiệt** 🟡 36,0–36,4 và 🔴 <36,0 — tôi tự tách đôi, chưa
   đối chiếu hướng dẫn Việt Nam.

### 2. Rà soát pháp lý sữa công thức

- [ ] Rà `corpus/knowledge/sua-cong-thuc.md` với luật sư theo **Nghị định
      100/2014/NĐ-CP**. Bài viết thuần hướng dẫn an toàn, không nhắc tên
      thương hiệu, và có ghi chú pháp lý — nhưng nếu app gắn affiliate thì
      ranh giới "thông tin" và "quảng cáo" phải do luật sư vạch, không phải
      do tôi.

---

## 🟡 Chặn việc lên mạng

### 3. Deploy Vercel + Neon

Cần tài khoản của bạn, tôi không tự làm được.

- [ ] Tạo Postgres trên Neon, lấy connection string.
- [ ] Đặt `DATABASE_URL` trên Vercel. **Bắt buộc là Postgres** — hệ thống
      file của Vercel chỉ đọc, SQLite sẽ bị xóa sạch mỗi lần deploy.
- [ ] Chạy `init_db()` lần đầu trên Postgres (hiện chưa có migration; xem
      mục 8).
- [ ] Deploy, kiểm `/khoe` trả 200.
- [ ] Tạo một hồ sơ thật, ghi vài bản ghi, kiểm dữ liệu còn sau deploy lần hai.

`vercel.json` và `api/index.py` đã sẵn sàng, `app/db.py` đã tự nhận ra
Postgres hay SQLite.

### 4. ~~Lịch tiêm chủng~~ ✅ Xong ở pha 6

Phủ 0–24 tháng (20 mũi, loại mũi 7 tuổi). Có `app/core/vaccination.py`, 4
route, 2 template, ô nhắc trên trang chính, và số liệu "vì sao phải tiêm"
(số ca mắc từ WHO GHO + tỉ lệ tiêm từ UNICEF). Không lưu giá, không nêu tên
thương hiệu.

Việc còn lại của phần này:

- [ ] **Kiểm cổng Cục Phòng bệnh** xem đã có bảng lịch chính thức thay thế
      Thông tư 52/2025 chưa (bị bãi bỏ từ 01/7/2026, chưa có bảng thay thế).
      Giao diện đang nói rõ điều này, nhưng nó cần được kiểm lại trước khi
      phát hành.
- [ ] **Duyệt y khoa phần nội dung mới.** `spec_text` / `if_missed` /
      `parent_note` của 19 mũi ngoài tháng đầu là do dự án diễn đạt lại,
      không trích nguyên văn thông tư — xem khóa `_content_review` trong
      `vaccination-vn.json`.
- [ ] 🔴 **Giấy phép WHO GHO.** Số ca mắc bệnh lấy từ WHO Global Health
      Observatory, công bố theo CC BY-NC-SA 3.0 IGO. **NC = không dùng
      thương mại.** Nếu app gắn affiliate thì phải xin phép WHO hoặc bỏ
      phần số ca mắc. Phần tỉ lệ tiêm (UNICEF, CC BY 3.0 IGO) không vướng.
      Cùng loại vấn đề với chuẩn tăng trưởng WHO.
- [ ] Chưa dùng `gestational_age_weeks()` để tự động cảnh báo ngưỡng hoãn
      tiêm cho bé sinh non dưới 34 tuần. Hiện chỉ hiện khối quy tắc chung.

## 🟢 Làm được bất cứ lúc nào

### 5. Mở rộng kho theo dữ liệu thật

Bảng `qa_session` ghi lại câu nào rơi xuống tầng 3. **Đó là danh sách bài cần
viết, xếp sẵn theo thứ tự ưu tiên** — không cần đoán.

- [ ] Thêm route xem các câu tầng 3 (hoặc chỉ cần một câu SQL khi cần).
- [ ] Viết bài cho những câu lặp lại nhiều nhất.

Câu đầu tiên lộ ra theo cách này là *"bé hay vặn mình"*, đã bổ sung vào bài
*Mốc phát triển tháng đầu* kèm cảnh báo về việc tự bổ sung canxi/vitamin D.

### 6. Tầng 2 — kho dự phòng

Đã cài đặt đầy đủ, có test, nhưng **tắt**. Kho là 377 bài tiếng Anh, câu hỏi
là tiếng Việt; TF-IDF không bắc được cầu giữa hai ngôn ngữ.

- [ ] Viết hàm dịch truy vấn Việt → Anh, truyền vào `rag.ask(translate=...)`.
- [ ] Hoặc quyết định bỏ hẳn tầng 2 và dồn công vào mục 5. **Tôi nghiêng về
      phương án này** — một bài tiếng Việt đã duyệt có giá trị hơn ba bài
      tiếng Anh chưa duyệt, và tầng 2 thêm một phụ thuộc phải trả tiền.

### 7. Người chăm sóc — có model, dùng một nửa

`Caregiver` được tạo lúc lập hồ sơ và mọi bản ghi đều có `created_by`, nhưng
**không có cách đổi người đang ghi**. Nên nhật ký luôn ghi tên người đã lập
hồ sơ, dù thực tế là bố trực ca đêm.

- [ ] Thêm người chăm sóc thứ hai, và một nút đổi người đang ghi.
- [ ] Hiện tên người ghi trong nhật ký — đây chính là giá trị của việc bàn
      giao ca đêm, và hiện nó đang bị bỏ phí.

### 8. Nợ kỹ thuật

- [ ] **Migration.** Hiện dùng `Base.metadata.create_all()`. Đủ cho tới khi
      có dữ liệu thật; sau đó mỗi lần đổi schema là một lần mất dữ liệu.
      Alembic, hoặc chấp nhận và ghi rõ là chấp nhận.
- [ ] **Múi giờ.** `timezone_name` có trong model, mặc định
      `Asia/Ho_Chi_Minh`, nhưng chưa dùng tới. Cửa sổ 24 giờ hiện tính theo
      UTC. Với một app một gia đình thì chưa sai; với người dùng ở nước ngoài
      thì sai.
- [ ] **Chế độ ban đêm** đã có trong thiết kế (nền đen, chữ đỏ, tự bật
      21:00–06:00) — kiểm lại xem đã cài đặt đủ chưa.

### 9. Việc nghiên cứu còn mở

Chi tiết ở `docs/nguon-noi-dung.md` §9. Việc đáng làm nhất trong số đó:

- [ ] **Tìm báo cáo ca ngộ độc CO do nằm than tại BV Nhi Việt Nam.** Bài
      *Môi trường quanh bé* hiện lập luận bằng cơ chế; một ca bệnh thật của
      Việt Nam sẽ thuyết phục được ông bà theo cách mà cơ chế không làm được.
- [ ] **Lấy toàn văn QĐ 2323/QĐ-BYT (2025)** — Hướng dẫn quốc gia về chăm sóc
      trẻ sơ sinh, 663 trang. Đây là nguồn Việt Nam có thẩm quyền nhất và
      hiện ta chưa có nó.
- [ ] Kiểm cổng Cục Phòng bệnh xem đã có bảng lịch tiêm mới sau 01/7/2026 chưa.
- [ ] Xin phép WHO nếu thương mại hóa (chuẩn tăng trưởng).
- [ ] Email Raising Children Network xin phép (nguồn duy nhất có mốc phát
      triển 0–1 tháng).

---

## Thứ tự tôi đề nghị

1. **Mục 4** (lịch tiêm chủng) — phần khó đã xong, đây là chức năng hoàn chỉnh
   rẻ nhất còn lại, và nó cứu được mũi hay bị bỏ sót nhất ở Việt Nam.
2. **Mục 1** (duyệt y khoa) — chạy song song, vì nó phụ thuộc vào lịch của
   người khác chứ không phụ thuộc vào ta. Bắt đầu đi tìm người duyệt ngay hôm
   nay, đừng đợi code xong.
3. **Mục 3** (deploy) — khi có bản để người duyệt xem trên điện thoại thì việc
   duyệt dễ hơn nhiều so với đọc file markdown.
4. Phần còn lại theo nhu cầu thật.
