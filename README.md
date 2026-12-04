# Leon App

Ứng dụng web trả lời đúng một câu hỏi, cho bố mẹ lần đầu có con **0–1 tháng
tuổi**: *"cái này có bình thường không?"*

App biết ngày tuổi của bé và biết bố mẹ đã ghi những gì, nên nó trả lời theo
hoàn cảnh của chính đứa bé đó — khác với việc tra một bài viết chung.

Dùng trong gia đình, không công bố, không thương mại hóa.
Đang chạy tại https://leon-app-xi.vercel.app

## Chạy thử

```bash
python3.12 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
make dev      # http://localhost:8000
make test     # 679 bài
```

Cần Python **3.12** (xem `.python-version`). SQLAlchemy 2.0 không chạy trên
bản 3.9 có sẵn của macOS.

## Sáu tab

| Tab | Nội dung | Có dùng AI không |
|---|---|---|
| **Tổng quan** | Ngày tuổi, cờ đỏ, đối chiếu 24 giờ qua, dòng thời gian theo ngày (10 bài) | Không |
| **Nhật ký** | Bú · Ngủ · Tã · Tummy time, và Lịch sinh hoạt | Không |
| **Tăng trưởng** | Cân nặng, chiều dài, vòng đầu, so chuẩn WHO theo từng ngày tuổi | Không |
| **Tiêm chủng** | Lịch 0–24 tháng, 20 mũi, kèm số ca mắc bệnh tại Việt Nam | Không |
| **Hỏi đáp** | Hỏi đáp 3 tầng có trích nguồn, và 38 bài Kiến thức chia 8 nhóm | Chỉ tầng 2, đang tắt |
| **Tài khoản** | Hồ sơ bé, người ghi, đường link, đổi mã | Không |

Phần **Hoạt động** trong tab Nhật ký còn để trống, và app nói thẳng là chưa
làm thay vì bày một màn hình trống trông như tải hỏng.

## Những quyết định đáng chú ý

**Link bí mật thay cho tài khoản.** Không đăng ký, không mật khẩu — đường link
chính là chìa khóa. Lúc 3 giờ sáng, màn hình đăng nhập là một rào cản vô nghĩa.
Đổi được mã để thu hồi link cũ. Vì đường dẫn chính là mật khẩu nên app đặt
`referrer: same-origin`: không gửi nó sang tên miền nào khác.

**Cửa sổ 24 giờ trượt, không phải "hôm nay".** Lúc 9 giờ sáng không bé nào bú
đủ 8 cữ kể từ nửa đêm. Đối chiếu theo ngày lịch sẽ báo động sai mỗi sáng, và
một app báo sai mỗi sáng là app bị tắt thông báo sau ba ngày.

**Hai loại tuổi.** Bé sinh non được tính cả tuổi thực lẫn tuổi hiệu chỉnh.
Chuẩn WHO và mốc phát triển dùng tuổi hiệu chỉnh; vàng da, rụng rốn, lịch tiêm
và dòng thời gian dùng tuổi thực.

**Lưu UTC, hiện giờ địa phương.** Mọi mốc thời gian lưu bằng UTC và đi qua
`app/core/clock.py` khi hiện ra hoặc khi đọc từ biểu mẫu. Chừng nào app còn tự
ghi giờ bằng nút bấm thì không ai thấy sai; nó lộ ra ngay khi bố mẹ tự nhập
giờ — gõ "02:30" mà hiểu thành 02:30 UTC là cữ bú rạng sáng nhảy sang hôm sau.

**Ghi nhật ký hai kiểu.** Một chạm (bấm bắt đầu, bấm lại kết thúc) hoặc nhập
tay giờ bắt đầu và kết thúc. Không có JavaScript thì thấy cả hai cách cùng
lúc, vẫn dùng được cả hai. Giờ đã ghi sửa lại được.

**Lịch sinh hoạt là nhịp, không phải đồng hồ.** Ý tưởng vòng lặp Bú → Thức →
Ngủ → mẹ nghỉ mượn từ phương pháp E.A.S.Y. (Tracy Hogg), nhưng app không chép
nội dung sách: mọi con số tính ra từ `normal-ranges-by-day.json` và từ nhật ký
của chính bé, và app hiện phép tính đó ra. Trẻ dưới 1 tháng bú theo nhu cầu,
nên app không bao giờ nói "chưa tới giờ, đợi thêm" — có test chặn đúng câu đó.

**Màu trạng thái không được dùng để trang trí.** Xanh lá, hổ phách và đỏ trong
app này mang nghĩa y tế: bình thường · cần để ý · đi khám. Mọi màu trang trí
lấy từ họ lạnh. Và vì chế độ ban đêm nhuộm đỏ tất cả, mỗi mức đều có hình
riêng kèm chữ chứ không chỉ khác màu.

## An toàn

Dấu hiệu nguy hiểm được nhận ra bằng **mã nguồn, không qua AI** — cảnh báo hiện
ngay cả khi mất mạng hoặc hết hạn mức API. `corpus/reference/red-flags.yaml` tự
khai 15 câu hỏi **bắt buộc** ra mức đỏ và 5 câu **không được** báo động nhầm;
cả 20 câu là test chặn deploy. App không bao giờ đưa liều thuốc.

> ⚠️ **Chưa có bác sĩ duyệt nội dung.** Chủ dự án chấp nhận rủi ro này cho
> phạm vi dùng trong gia đình. Nếu mở cho người lạ thì bắt buộc có bác sĩ nhi
> hoặc nữ hộ sinh Việt Nam duyệt trước — xem `docs/viec-con-lai.md`.

## Cấu trúc

```
app/core/        nghiệp vụ thuần — không biết HTTP, không biết database
                 baby, growth, journal, routine, clock, safety, rag,
                 knowledge, timeline, vaccination, md, review
app/queries.py   truy vấn (chỗ duy nhất ánh xạ "loại trong URL" ↔ "bảng")
app/models.py    mô hình dữ liệu
app/main.py      33 route
app/templates/   giao diện; base.html chứa toàn bộ hệ thống thiết kế
migrations/      Alembic — 3 bản
corpus/timeline/   10 bài theo ngày tuổi
corpus/knowledge/  38 bài kiến thức, 8 nhóm
corpus/reference/  dữ liệu code đọc trực tiếp, không qua AI
tools/           script sinh dữ liệu tham chiếu, chạy offline
tests/           679 bài
```

Giao diện không có bước build và không nạp thư viện của bên thứ ba — không
Tailwind CDN, không htmx. Toàn bộ CSS nằm trong `base.html` và mọi màu đi qua
biến, nên chế độ ban đêm chỉ cần định nghĩa lại bảng biến ở một chỗ.

## Thư viện

`requirements.txt` chỉ chứa thứ app **cần khi chạy**, vì file này đi thẳng vào
gói hàm trên Vercel và gói hàm có giới hạn dung lượng. Những thứ chỉ dùng lúc
phát triển — pytest, httpx, alembic — nằm ở `requirements-dev.txt`.

`tests/test_requirements.py` đọc mọi lệnh import trong `app/` và `api/` rồi đối
chiếu với `requirements.txt`. Bài test đó sinh ra từ một lỗi thật: `pyyaml` từng
chỉ nằm ở requirements-dev, và production chạy được là nhờ may — nó đi ké
`uvicorn[standard]`.

## Đổi cấu trúc database

Alembic. **Chạy `alembic upgrade head` lên Neon TRƯỚC khi push code**, vì push
là deploy ngay, và code mới chạy trên bảng cũ là lỗi 500. Quy trình đầy đủ ở
`docs/huong-dan-deploy.md`.

`init_db()` trong `app/db.py` chỉ tạo bảng trên SQLite cho máy dev và cho test.
Trên Postgres nó không làm gì: `create_all()` biết thêm bảng còn thiếu nhưng
không biết sửa bảng đã có, để nó chạy song song với Alembic là có hai nguồn sự
thật.

## Triển khai

Vercel + Neon Postgres, push lên `main` là tự deploy. Cần `DATABASE_URL` trỏ
tới Postgres — Vercel có filesystem chỉ đọc nên SQLite sẽ mất dữ liệu sau mỗi
lần deploy. Xem `.env.example` và `docs/huong-dan-deploy.md`.

## Tài liệu

| File | Nội dung |
|---|---|
| `docs/huong-dan-deploy.md` | Deploy, migration, các lỗi đã gặp và cách chữa |
| `docs/viec-con-lai.md` | Việc còn lại, có ghi thứ tự đề nghị |
| `docs/nguon-noi-dung.md` | Nguồn nội dung và giấy phép từng nguồn |
| `docs/specs/` | Thiết kế ban đầu |
