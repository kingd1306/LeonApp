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

## Bước 1 — Đưa code lên GitHub

Vercel deploy từ một repo Git. Repo hiện đang nằm trên máy bạn.

**1.1.** Tạo repo mới ở https://github.com/new

- Tên: `leon-app` (hoặc gì cũng được)
- **Chọn Private.** Repo này chứa nội dung y tế chưa qua rà soát, và sau
  này sẽ có lịch sử commit của dữ liệu gia đình. Không có lý do gì để công khai.
- **Không** tick "Add a README file" — repo đã có sẵn.

**1.2.** Trên máy, trong thư mục `Leon App`:

```bash
git remote add origin https://github.com/<tên-tài-khoản>/leon-app.git
git branch -M main
git push -u origin main
```

Nếu nó hỏi mật khẩu: GitHub không nhận mật khẩu tài khoản từ lâu rồi. Tạo
một Personal Access Token ở https://github.com/settings/tokens và dán token
đó vào chỗ mật khẩu.

**Kiểm tra:** mở repo trên GitHub, thấy thư mục `app/`, `corpus/`, `tests/`.

---

## Bước 2 — Tạo database trên Neon

**2.1.** Đăng ký ở https://neon.com — đăng nhập bằng GitHub cho nhanh.

**2.2.** Tạo project mới:

- Project name: `leon-app`
- Postgres version: để mặc định
- **Region: chọn `Asia Pacific (Singapore)`** — gần Việt Nam nhất, mỗi
  truy vấn nhanh hơn vài trăm mili giây so với region ở Mỹ.

**2.3.** Sau khi tạo xong, Neon hiện ô **Connection string**. Copy nó. Nó
trông như:

```
postgresql://leon_owner:npg_XXXXXXXX@ep-xxx-xxx.ap-southeast-1.aws.neon.tech/leon?sslmode=require
```

- Nếu có lựa chọn **Pooled connection** thì chọn cái đó — nó hợp với
  serverless hơn.
- ⚠️ Chuỗi này **là mật khẩu**. Đừng dán vào chat, đừng commit vào git.

---

## Bước 3 — Tạo bảng trong database

Chạy **một lần**, trên máy bạn, trỏ vào Neon:

```bash
cd "/Users/khiem/Leon App"
DATABASE_URL='<dán chuỗi ở bước 2.3 vào đây>' .venv/bin/python -I tools/tao_bang.py
```

Giữ nguyên dấu nháy đơn quanh chuỗi — trong đó có ký tự `?` và `&` mà shell
sẽ hiểu nhầm nếu không có nháy.

**Kết quả mong đợi:**

```
Đã tạo 8 bảng:
  - baby
  - caregiver
  - diaper_record
  - feeding_record
  - growth_record
  - qa_session
  - sleep_record
  - vaccination_record

Xong. Giờ deploy được rồi.
```

**Nếu lỗi `ModuleNotFoundError: No module named 'psycopg'`** → chạy
`.venv/bin/pip install -r requirements.txt` rồi thử lại.

**Nếu lỗi `connection refused` hoặc timeout** → kiểm lại đã copy đủ chuỗi
chưa (nó dài, dễ copy thiếu đuôi `?sslmode=require`).

---

## Bước 4 — Deploy lên Vercel

**4.1.** Đăng ký ở https://vercel.com/signup — đăng nhập bằng GitHub.

**4.2.** Bấm **Add New… → Project**, chọn repo `leon-app` vừa đẩy lên.

**4.3.** Ở màn hình cấu hình, **trước khi bấm Deploy**:

- Framework Preset: **Other** (Vercel có thể tự đoán sai)
- Build/Output/Install Command: **để trống hết**. File `vercel.json` trong
  repo đã khai báo đủ.
- Mở mục **Environment Variables**, thêm:

  | Name | Value |
  |---|---|
  | `DATABASE_URL` | chuỗi ở bước 2.3 |

  Tick cho cả ba môi trường (Production, Preview, Development).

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
