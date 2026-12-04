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
  hiện ra rất khó hiểu. `tools/tao_bang.py` tự chọn đúng chuỗi.

### Nếu cần lấy lại biến

```bash
neon env pull        # ghi lại .env.local
```

---

## Bước 4 — Deploy lên Vercel

**4.1.** Đăng ký ở https://vercel.com/signup — đăng nhập bằng GitHub.

**4.2.** Bấm **Add New… → Project**, chọn repo `leon-app` vừa đẩy lên.

**4.3.** Ở màn hình cấu hình, **trước khi bấm Deploy**:

- Framework Preset: **Other** (Vercel có thể tự đoán sai)
- Build/Output/Install Command: **để trống hết**. File `vercel.json` trong
  repo đã khai báo đủ.
- Mở mục **Environment Variables**, thêm:

  | Name | Lấy ở đâu |
  |---|---|
  | `DATABASE_URL` | dòng `DATABASE_URL` trong `.env.local` |

  Tick cho cả ba môi trường (Production, Preview, Development).

  ⚠️ **Bước này bắt buộc làm tay.** `.env.local` không được đẩy lên GitHub,
  nên Vercel không có đường nào tự thấy nó. Mở file bằng trình soạn thảo,
  copy đúng dòng `DATABASE_URL` — **đừng copy `DATABASE_URL_UNPOOLED`**,
  chuỗi đó không đi qua pooler và sẽ cạn giới hạn kết nối của Neon.

**4.4.** Bấm **Deploy**. Chờ 1–3 phút.

---

## Bước 5 — Kiểm tra

**5.1.** Vercel cho một địa chỉ dạng `https://leon-app-xxx.vercel.app`.
Mở `https://<địa-chỉ>/khoe` — phải thấy chữ `ok`.

**5.2.** Mở trang chủ `https://<địa-chỉ>/`, tạo hồ sơ cho bé.

**5.3.** **Kiểm tra quan trọng nhất:** vào Vercel → Deployments → bấm
**Redeploy**. Chờ xong rồi mở lại link bí mật của bé. **Dữ liệu phải còn
nguyên.** Nếu mất, nghĩa là `DATABASE_URL` chưa được đọc và app đang ghi
vào SQLite trong hệ thống file tạm — quay lại bước 4.3.

**5.4.** Lưu link bí mật vào màn hình chính điện thoại:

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

⚠️ **Nhưng nếu lần cập nhật đó đổi cấu trúc database** (thêm cột, đổi tên
bảng), `tools/tao_bang.py` **không** sửa bảng đã có — nó chỉ tạo bảng còn
thiếu. Đây là nợ kỹ thuật đã ghi trong `docs/viec-con-lai.md` mục 8, và nó
là việc duy nhất trong danh sách mà để muộn thì mất dữ liệu không lấy lại
được. Trước khi làm thay đổi kiểu đó, hãy sao lưu: Neon → project →
**Backups**, hoặc chạy `pg_dump`.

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
