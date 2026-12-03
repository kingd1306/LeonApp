# Leon App

Ứng dụng web trả lời đúng một câu hỏi, cho bố mẹ lần đầu có con **0–1 tháng
tuổi**: *"cái này có bình thường không?"*

App biết ngày tuổi của bé và biết dữ liệu bố mẹ đã ghi, nên nó trả lời theo
hoàn cảnh của chính đứa bé đó — khác với việc tra một bài viết chung.

## Chạy thử

```bash
make dev     # http://localhost:8000
make test
```

Cần Python 3.12 trở lên (SQLAlchemy 2.0 không chạy trên 3.9 của macOS).

## Bốn chức năng

| | Chức năng | Có dùng AI không |
|---|---|---|
| 🧭 | **Dòng thời gian** theo ngày tuổi — 10 bài, mỗi bài 4 mục | Không |
| 📝 | **Nhật ký** bú/ngủ/tã, đối chiếu khoảng bình thường trong 24 giờ qua | Không |
| 📈 | **Tăng trưởng** so chuẩn WHO theo từng ngày tuổi | Không |
| 💬 | **Hỏi đáp** 3 tầng, có trích nguồn | Chỉ tầng 2, hiện đang tắt |

## Ba quyết định đáng chú ý

**Link bí mật thay cho tài khoản.** Không đăng ký, không mật khẩu — đường link
chính là chìa khóa. Lúc 3 giờ sáng, màn hình đăng nhập là một rào cản vô nghĩa.
Đổi được mã để thu hồi link cũ.

**Cửa sổ 24 giờ trượt, không phải "hôm nay".** Lúc 9 giờ sáng không bé nào bú đủ
8 cữ kể từ nửa đêm. Đối chiếu theo ngày lịch sẽ báo động sai mỗi sáng, và một
app báo sai mỗi sáng là app bị tắt thông báo sau ba ngày.

**Hai loại tuổi.** Bé sinh non được tính cả tuổi thực lẫn tuổi hiệu chỉnh.
Chuẩn WHO và mốc phát triển dùng tuổi hiệu chỉnh; vàng da, rụng rốn, lịch tiêm
và dòng thời gian dùng tuổi thực.

## An toàn

Dấu hiệu nguy hiểm được nhận ra bằng **mã nguồn, không qua AI** — cảnh báo hiện
ngay cả khi mất mạng hoặc hết hạn mức API. `corpus/reference/red-flags.yaml` tự
khai 15 câu hỏi **bắt buộc** phải ra mức đỏ và 5 câu **không được** báo động
nhầm; cả 20 câu là test chặn deploy. App không bao giờ đưa liều thuốc.

> ⚠️ **Chưa có bác sĩ duyệt nội dung.** Bắt buộc có bác sĩ nhi hoặc nữ hộ sinh
> Việt Nam duyệt trước khi dùng thật.

## Cấu trúc

```
app/core/     nghiệp vụ thuần — không biết HTTP, không biết database
app/queries.py truy vấn
app/main.py   route
corpus/timeline/   10 bài nội dung
corpus/reference/  dữ liệu code đọc trực tiếp, không qua AI
tools/        script sinh dữ liệu tham chiếu, chạy offline
```

## Triển khai

Cần `DATABASE_URL` trỏ tới Postgres (Vercel có filesystem chỉ đọc nên SQLite sẽ
mất dữ liệu sau mỗi lần deploy). Xem `.env.example`.
