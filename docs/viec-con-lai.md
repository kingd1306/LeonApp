# Việc còn lại

Cập nhật 2026-12-04, sau pha 6 (tiêm chủng).

## ⚠️ Phạm vi sử dụng đã chốt: DÙNG CÁ NHÂN TRONG GIA ĐÌNH

Chủ dự án chốt ngày 04/12/2026: app dùng riêng cho gia đình, **không phát
hành công khai, không thương mại hóa**. Quyết định này thay đổi hẳn ba việc
vốn đang chặn — xem mục 1 và 2 dưới đây.

**Nếu một ngày nào đó quyết định này đổi, cả ba việc đó quay lại ngay lập
tức, trước khi có người lạ đầu tiên mở app.** Đó không phải là việc làm sau;
chúng chặn ở đúng thời điểm app thôi là của riêng gia đình.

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

## ✅ Không còn chặn — vì app dùng cá nhân

### 1. Duyệt y khoa — chủ dự án chấp nhận rủi ro

Không có bác sĩ nào duyệt nội dung. Chủ dự án chấp nhận điều này cho việc
dùng trong gia đình, dựa trên việc nội dung được viết từ NHS, WHO và
MedlinePlus, và mỗi bài đều trích nguồn.

Giao diện nói đúng như vậy: *"viết từ NHS, WHO và MedlinePlus, mỗi bài có
trích nguồn ở cuối. Chưa qua rà soát của nhân viên y tế."*

Cơ chế ghi nhận việc duyệt đã có sẵn (`app/core/review.py`, sổ ở
`corpus/reference/duyet-y-khoa.json`, hiện để trống) — khi nào có người
duyệt thật thì chạy `tools/ghi_duyet.py`. Nó lưu kèm mã băm nội dung, nên
file nào bị sửa sau khi duyệt sẽ tự quay về trạng thái "đã sửa sau khi
duyệt".

**Ba chỗ chủ dự án nên tự biết là tôi đã phải tự quyết**, vì chúng không có
câu trả lời thống nhất:

1. **Chăm sóc rốn** — WHO, Nhi TW và Nhi Đồng 1 hướng dẫn khác nhau. Bài
   nói thẳng là có bất đồng và bảo theo nơi sinh.
2. **Vitamin D** — bài không đưa liều, chỉ dẫn khuyến cáo NHS và bảo hỏi
   bác sĩ. Khuyến cáo Việt Nam có thể khác.
3. **Ngưỡng hạ thân nhiệt** 🟡 36,0–36,4 và 🔴 dưới 36,0 — tôi tự tách đôi,
   chưa đối chiếu hướng dẫn Việt Nam.

### 2. Giấy phép và pháp lý — không áp dụng khi dùng cá nhân

Ba việc sau **chỉ phát sinh khi phát hành hoặc thương mại hóa**:

- **WHO GHO** (số ca mắc bệnh, `vaccine-impact.json`) — CC BY-NC-SA 3.0 IGO,
  NC = không thương mại. Dùng cá nhân thì không vướng.
- **Chuẩn tăng trưởng WHO** — cần xin phép nếu thương mại hóa.
- **Nghị định 100/2014/NĐ-CP** (bài sữa công thức) — quy định về quảng cáo,
  không áp dụng cho một app không phát hành.

Phần tỉ lệ tiêm chủng lấy từ UNICEF là CC BY 3.0 IGO — thương mại được,
không vướng trong mọi trường hợp.

---

## 🟡 Nếu muốn mở app trên điện thoại ngoài mạng nhà

### 3. ~~Deploy Vercel + Neon~~ ✅ Xong 04/12/2026 — https://leon-app-xi.vercel.app

Đã nối GitHub: push lên `main` là tự deploy.

Cần tài khoản của bạn, tôi không tự làm được. Với app dùng cá nhân, đây
không còn là việc chặn mà là việc tiện: deploy xong thì mở được từ điện
thoại ở bất cứ đâu, và cả hai vợ chồng dùng chung một link.

⚠️ Link bí mật là thứ duy nhất bảo vệ dữ liệu của bé. Ai có link là xem
được. Đừng đưa link vào nhóm chat đông người; cần thu hồi thì bấm đổi mã.

- [x] Tạo Postgres trên Neon, lấy connection string.
- [x] Đặt `DATABASE_URL` trên Vercel. **Bắt buộc là Postgres** — hệ thống
      file của Vercel chỉ đọc, SQLite sẽ bị xóa sạch mỗi lần deploy.
- [x] Chạy `init_db()` lần đầu trên Postgres (hiện chưa có migration; xem
      mục 8).
- [x] Deploy, kiểm `/khoe` trả 200.
- [x] Tạo một hồ sơ thật, ghi vài bản ghi, kiểm dữ liệu còn sau deploy lần hai.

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

- [x] **Migration.** ✅ Xong 04/12/2026 — Alembic. Bản nền
      `ab57aeb145aa` mô tả đúng schema đang chạy; cả Neon production lẫn
      `leon.db` đã được `stamp` vào bản đó. `init_db()` giờ chỉ tạo bảng
      trên SQLite. Quy trình đổi schema ở `docs/huong-dan-deploy.md`.
      `tests/test_migrations.py` bắt trường hợp sửa model mà quên sinh
      migration — loại lệch mà test thường không thấy, vì test cũng dựng
      bảng từ chính model.
- [ ] **Múi giờ.** `timezone_name` có trong model, mặc định
      `Asia/Ho_Chi_Minh`, nhưng chưa dùng tới. Cửa sổ 24 giờ hiện tính theo
      UTC. Với một app một gia đình thì chưa sai; với người dùng ở nước ngoài
      thì sai.
- [x] **Chế độ ban đêm** ✅ đã kiểm 04/12/2026: có đủ trong
      `app/templates/base.html`, tự bật 21:00–06:00 và nhớ lựa chọn tay
      trong `localStorage`. Nó đọc giờ từ trình duyệt nên không dính lỗi
      múi giờ UTC ở gạch đầu dòng trên.

### 11. Thanh tab — quyết định đã sửa một lần

Ban đầu năm tab, Tăng trưởng nằm trong Tổng quan với lý do "nó CHÍNH LÀ
tình trạng của bé". Lý luận nghe xuôi nhưng hỏng trên thực tế: chủ dự án
mở app lên và không tìm thấy chỗ ghi cân nặng. Phân loại cho gọn mà người
dùng không tìm ra thì phân loại đó sai.

Giờ sáu tab: Tổng quan · Nhật ký · Tăng trưởng · Tiêm chủng · Hỏi đáp ·
Tài khoản. Nhãn xuống hai dòng, vừa trên màn hình 375px (iPhone SE).

Hai chỗ vẫn nằm lồng bên trong, và lần này có lý do khác: Kiến thức trong
Hỏi đáp, Lịch sinh hoạt trong Nhật ký — chúng trả lời cùng một câu hỏi với
tab chứa chúng, và đều có đường dẫn thấy được từ trang gốc của tab.

- [ ] Nếu sau này thêm phần thứ bảy thì không nhét thêm ô được nữa. Lúc đó
      phải đổi ô cuối thành "Thêm", như cách phần lớn app làm.

### 10. Lịch sinh hoạt — ✅ làm 04/12/2026, còn mở vài chỗ

Nhịp Bú → Thức → Ngủ gợi ý theo ngày tuổi, bố mẹ tự chỉnh được.
`app/core/routine.py`.

Ý tưởng vòng lặp lấy từ phương pháp E.A.S.Y. (Tracy Hogg, *Secrets of the
Baby Whisperer*). **Không chép nội dung sách** — sách có bản quyền, và một
bảng giờ viết cho "trẻ sơ sinh nói chung" cũng không phải thứ app này muốn
đưa ra. Mọi con số tính từ `normal-ranges-by-day.json` (NHS/WHO) và từ nhật
ký của chính bé.

- [ ] Nhịp hiện giống nhau cho mọi ngày tuổi vì bảng tham chiếu đặt 8–12 cữ
      và 14–17 giờ ngủ như nhau suốt tháng đầu. Đúng theo nguồn, nhưng thực
      tế bé 25 ngày thức lâu hơn bé 5 ngày. Muốn khác đi thì phải tìm được
      nguồn có số liệu thời gian thức theo tuần tuổi — chưa tìm được nguồn
      nào đủ chắc.
- [ ] Số cữ không chia hết 1440 phút thì vòng cuối lệch vài phút so với mốc
      hôm sau. Không sửa vì giao diện đã ghi "khoảng".
- [ ] Chưa đối chiếu nhịp gợi ý với nhịp thật của bé ("bé đang lệch 40 phút
      so với nhịp"). Làm được, nhưng phải cẩn thận để không biến thành chấm
      điểm bố mẹ.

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

Vì app dùng cá nhân, phần lớn danh sách trên không còn gấp. Ba việc đáng làm
theo thứ tự:

1. **Mục 3** (deploy) — để dùng được thật trên điện thoại, không phải chạy
   server trên máy tính.
2. **Mục 8, gạch đầu dòng migration** — ngay khi có dữ liệu thật của bé,
   mỗi lần đổi schema là một lần có thể mất dữ liệu. Đây là việc duy nhất
   trong danh sách mà để muộn thì mất thứ không lấy lại được.
3. **Mục 7** (đổi người chăm sóc) — nếu hai vợ chồng cùng ghi nhật ký thì
   đây là thứ làm việc bàn giao ca đêm có giá trị thật.
