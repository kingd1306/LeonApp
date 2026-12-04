# Hướng dẫn deploy Leon App

Từng bước, làm một lần. Khoảng 30–45 phút nếu mọi thứ trơn tru.

Kết quả: một đường link mở được từ điện thoại ở bất cứ đâu, dữ liệu lưu
trên Postgres nên không mất khi deploy lại.

**Tốn tiền không:** không. Gói miễn phí của cả Vercel lẫn Neon đủ xa cho
một app gia đình.

---

## Trước khi bắt đầu

Cần có:

- [ ] Tài khoản GitHub — https://github.com/signup
- [ ] `git` trên máy (`git --version` để kiểm tra)
- [ ] Repo này đã commit hết (`git status` phải sạch)

---

## Bước 1 — Đưa code lên GitHub ✅ ĐÃ XONG

Repo: **https://github.com/kingd1306/LeonApp** (Private, nhánh `main`).

Đã làm ngày 04/12/2026. Hai điều đã xử lý lúc đó, ghi lại để nhớ:

- **Lịch sử commit đã được viết lại** để bỏ email công ty. Mọi commit nay
  mang `kingd1306 <208101152+kingd1306@users.noreply.github.com>` — địa chỉ
  ẩn danh GitHub cấp, liên kết đúng tài khoản mà không lộ email nào.
- **Repo này xác thực qua `gh`, cấu hình cục bộ.** Máy có hai tài khoản
  GitHub; `git config --local credential.https://github.com.helper` trỏ
  riêng repo này vào `gh`, nên không phụ thuộc tài khoản nào đang hoạt
  động. Đổi tài khoản làm việc bằng `gh auth switch`.

Từ đây về sau chỉ cần `git push` như bình thường.

---

## Bước 2 và 3 — Database trên Neon ✅ ĐÃ XONG

Làm ngày 04/12/2026 bằng Neon CLI thay vì làm tay trên web.

- Project `lucky-pond-87248946`, nhánh `production`, **region Singapore**
- 8 bảng đã tạo
- `neon deploy` đã ghi 5 biến vào `.env.local` — file này **bị git chặn**,
  không bao giờ lên GitHub
- `app/config.py` nay đọc cả `.env` và `.env.local`, `.env.local` thắng khi
  trùng khóa. Biến môi trường thật vẫn thắng cả hai — đó là lý do test
  không bị kéo sang database thật, và là lý do Vercel chỉ cần đặt biến
  trong Environment Variables.

Đã kiểm thật: chạy app cục bộ trỏ vào Neon, tạo hồ sơ, ghi bú/tã/cân nặng/
mũi tiêm, **tắt server bật lại** — dữ liệu còn nguyên. Dữ liệu thử đã xóa
sạch sau khi kiểm.

### Hai chuỗi kết nối, dùng khác nhau

Neon đưa `DATABASE_URL` (qua pooler) và `DATABASE_URL_UNPOOLED` (trực tiếp).

- **Ứng dụng** dùng chuỗi pooled — đúng cho môi trường serverless.
- **Tạo và đổi cấu trúc bảng** dùng chuỗi trực tiếp. PgBouncer ở chế độ
  transaction không giữ được trạng thái mà DDL dài cần, và lỗi kiểu đó
  hiện ra rất khó hiểu. Alembic tự chọn đúng chuỗi (`settings.ddl_url`).

### Nếu cần lấy lại biến

```bash
neon env pull        # ghi lại .env.local
```

---

## Bước 4 và 5 — Deploy lên Vercel ✅ ĐÃ XONG

Làm ngày 04/12/2026 bằng Vercel CLI, không qua dashboard.

**Địa chỉ app: https://leon-app-xi.vercel.app**

### Đã chạy những lệnh gì

```sh
npm install --global vercel@latest
vercel login                      # mở trình duyệt, bạn tự bấm
vercel link --yes --project leon-app
vercel env add DATABASE_URL production   # đọc thẳng từ .env.local qua ống
vercel deploy --prod --yes
```

Lệnh thứ tư là lý do hướng dẫn cũ ở đây đã bị xóa. Bản cũ bắt mở
`.env.local` bằng trình soạn thảo rồi dán chuỗi kết nối vào ô Environment
Variables trên dashboard. Có CLI thì chuỗi đi thẳng từ file sang Vercel qua
ống, không hiện trên màn hình, không nằm trong lịch sử shell, không qua
clipboard. Trên Vercel nó được lưu kiểu **Secret** — chính bạn mở dashboard
cũng chỉ thấy chữ `Hidden`.

Vẫn là chuỗi **`DATABASE_URL`** (qua pooler), không phải
`DATABASE_URL_UNPOOLED`. Chuỗi trực tiếp chỉ dùng cho việc tạo/sửa bảng từ
máy bạn — xem `migrations/env.py`.

### Hai thứ phải sửa mới deploy được

**`vercel.json` khai sai runtime.** Có dòng `"runtime": "python3.12"` trong
mục `functions`. Vercel từ chối: *Function Runtimes must have a valid
version*. Phiên bản Python **không** khai ở đó — nó đọc từ `.python-version`,
`pyproject.toml` hoặc `Pipfile.lock`. Đã xóa dòng đó và thêm file
`.python-version` ghi `3.12`, khớp với `.venv` trên máy.

**`.vercelignore` chưa chặn file bí mật.** Đã thêm `.env*`, `.neon/`,
`.vercel/`, `node_modules/`. Không có mấy dòng này thì `.env.local` — nơi
chứa cả hai chuỗi kết nối — được gói chung vào hàm và đẩy lên server.

### Đã kiểm thật

| Kiểm | Kết quả |
|---|---|
| `/khoe` từ ngoài internet | HTTP 200, trả `ok` |
| Trang chủ | HTTP 200, đúng tiêu đề tiếng Việt |
| Tạo hồ sơ → ghi bú, tã, cân nặng | 4 bản ghi vào Neon |
| **Deploy lần hai rồi mở lại link** | **Dữ liệu còn nguyên**, phân vị WHO tính đúng |
| Dọn | Đã xóa sạch hồ sơ kiểm thử, bảng `baby` còn 0 hàng |

Dòng in đậm là phép thử duy nhất có ý nghĩa. `/khoe` trả 200 chỉ chứng minh
app chạy; nó không phân biệt được app đang ghi vào Neon hay đang ghi vào
SQLite trong ổ đĩa tạm của Vercel. Chỉ khi deploy đè lên — tức ổ tạm bị xóa —
mà dữ liệu vẫn còn, mới biết nó nằm ở Neon.

### Hai việc còn mở

**Đã nối GitHub ✅ (04/12/2026).** Push lên `main` là Vercel tự deploy.
Vẫn deploy tay được bằng `vercel deploy --prod` khi muốn chủ động thời điểm.

Để lại đây vì nó tốn một buổi: lúc đầu tài khoản Vercel đăng nhập bằng
email, không có **Login Connection** tới GitHub. Hai hệ quả, hệ quả thứ hai
rất khó đoán:

1. `vercel git connect` bị từ chối.
2. `vercel deploy` hỏng — nhưng **chỉ khi cây làm việc sạch**. Không còn
   file chưa commit thì CLI gắn thông tin commit vào bản deploy, Vercel đối
   chiếu tác giả commit với chủ tài khoản, và tác giả ở đây là
   `...@users.noreply.github.com` trong khi tài khoản là một email khác →
   *The commit author doesn't have access to this team*. Còn file chưa
   commit thì CLI không gắn gì, nên deploy lại chạy. Nghĩa là lỗi xuất hiện
   đúng vào lúc mọi thứ gọn gàng nhất.

Chữa: https://vercel.com/account/settings/authentication → **Login
Connections** → nối GitHub. Repo private thì còn phải cấp quyền cho
**Vercel GitHub App**: https://github.com/settings/installations → Vercel →
Configure → thêm repo. Nối tài khoản và cấp quyền cho App là hai việc khác
nhau — làm việc đầu mà quên việc sau thì lỗi đổi từ "chưa nối tài khoản"
sang "không truy cập được repo", dễ tưởng là vẫn chưa nối xong.

**Còn một Protection Bypass Secret.** Lệnh `vercel curl` tự tạo một mã bỏ
qua xác thực để kiểm tra deployment. Production vốn đã mở công khai nên mã
này không cho thêm quyền gì, nhưng nó vẫn là một chìa khóa đang tồn tại.
Xóa ở Project Settings → Deployment Protection → Protection Bypass for
Automation.

### Lưu link vào màn hình chính điện thoại

- iPhone (Safari): nút Chia sẻ → *Thêm vào MH chính*
- Android (Chrome): menu ⋮ → *Thêm vào Màn hình chính*

Làm trên cả máy hai vợ chồng. Hai người cùng một link thì nhật ký chung.

---

## Khi gặp lỗi

| Hiện tượng | Nguyên nhân thường gặp |
|---|---|
| `500` ở mọi trang | Thiếu `DATABASE_URL`, hoặc chưa chạy bước 3 |
| `TemplateNotFound` | `vercel.json` bị sửa mất `includeFiles` |
| `No module named 'psycopg2'` | Dùng bản `app/db.py` cũ — kéo code mới nhất về |
| `FileNotFoundError: ...corpus/...` | `corpus/**` không được đóng gói — kiểm `vercel.json` |
| `too many connections` | Dùng Pooled connection string ở bước 2.3 |
| Dữ liệu mất sau mỗi lần deploy | App đang ghi SQLite — xem bước 5.3 |

Xem log lỗi thật: Vercel → project → **Logs**, rồi mở lại trang bị lỗi.

---

## Bảo mật — đọc một lần rồi nhớ

**Link bí mật là thứ duy nhất bảo vệ dữ liệu của bé.** Không có mật khẩu,
không có đăng nhập. Ai có link là xem được hết.

- Đừng dán link vào nhóm chat đông người hay mạng xã hội.
- Cần thu hồi: mở link → **Liên kết** → **Đổi mã**. Link cũ chết ngay, và
  mọi người đang dùng phải nhận link mới.
- `DATABASE_URL` chỉ nằm ở hai chỗ: Neon và Environment Variables của
  Vercel. Không bao giờ nằm trong git.

---

## Sau này muốn cập nhật app

```bash
git add -A
git commit -m "..."
git push
```

Vercel tự deploy lại khi có commit mới trên `main`. Khoảng 1–2 phút.

### Khi lần cập nhật đó đổi cấu trúc database

Thêm cột, đổi tên bảng, thêm ràng buộc — những thứ này do **Alembic** lo.
Quy trình đầy đủ:

```bash
# 1. Sửa app/models.py
# 2. Sinh migration từ chỗ khác nhau giữa model và database
.venv/bin/alembic revision --autogenerate -m "them cot ghi_chu vao baby"

# 3. ĐỌC file vừa sinh ra trong migrations/versions/.
#    Autogenerate đoán, không hiểu. Nó không phân biệt được "đổi tên cột"
#    với "xóa cột cũ rồi thêm cột mới" — và hai việc đó khác nhau ở chỗ
#    một việc giữ dữ liệu, việc kia xóa sạch.

# 4. Thử trên máy mình trước
.venv/bin/alembic -x url="sqlite:///$(pwd)/leon.db" upgrade head

# 5. Chạy test — có bài tự so model với migration
.venv/bin/python -m pytest

# 6. Sao lưu production: Neon → project → Backups

# 7. Chạy lên production
.venv/bin/alembic upgrade head

# 8. Deploy code mới
vercel deploy --prod
```

Thứ tự bước 7 trước bước 8 là cố ý: thêm cột trước rồi mới đưa code dùng
cột đó lên. Làm ngược lại thì có một khoảng thời gian code mới đang chạy
trên bảng cũ, và mỗi request vào đúng chỗ đó là một lỗi 500.

Lùi lại một bước: `.venv/bin/alembic downgrade -1`.

Xem đang ở đâu: `.venv/bin/alembic current` · xem lịch sử:
`.venv/bin/alembic history`.

⚠️ **App không tự chạy migration lúc khởi động, và đó là cố ý.** Trên
Vercel mỗi request có thể là một tiến trình mới; để nó tự nâng cấp là để
nhiều tiến trình cùng sửa cấu trúc một lúc. `init_db()` trong `app/db.py`
chỉ còn tạo bảng trên SQLite cho máy dev và cho test.

---

## Link tra cứu

| Việc | Link |
|---|---|
| Tạo repo GitHub | https://github.com/new |
| Personal Access Token | https://github.com/settings/tokens |
| Đăng ký Neon | https://neon.com |
| Đăng ký Vercel | https://vercel.com/signup |
| Biến môi trường trên Vercel | https://vercel.com/docs/environment-variables |
| Python trên Vercel | https://vercel.com/docs/functions/runtimes/python |
| Chuỗi kết nối Neon | https://neon.com/docs/connect/connect-from-any-app |
