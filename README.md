# Cafe Coffee — Katalog Menu (Secure Containerized Application)

Aplikasi web sederhana (Python/Flask + SQLite) berisi katalog menu café, login, RBAC (admin/user),
dikemas dengan Docker dan diberi security hardening dasar.

## Fitur
- **Katalog publik** (`/`): daftar menu Coffee & Non Coffee + gambar, pencarian, filter kategori.
- **Login** (`/login`) dengan password ter-hash, rate limit login, CSRF token.
- **Dashboard** (`/dashboard`): statistik menu, untuk semua user yang login (read-only).
- **Admin** (`/admin`): tambah / ubah / hapus menu + audit log. Hanya role `admin`.

## Struktur
```
app.py  requirements.txt  Dockerfile  .dockerignore  docker-compose.yml  .env.example
templates/  static/{css,js,img}/  tests/  tools/generate_images.py
```

## Menjalankan dengan Docker
```bash
cp .env.example .env          # lalu EDIT semua nilainya (SECRET_KEY, password)
docker build -t cafe-katalog .
docker run -d --name cafe -p 5000:5000 --env-file .env -v cafe-data:/data cafe-katalog
# buka http://localhost:5000
```
Atau: `docker compose up -d --build` (sudah memakai read-only filesystem, cap_drop ALL, no-new-privileges).

Perintah bukti untuk screenshot: `docker images`, `docker ps`, `docker exec cafe id` (harus `uid=10001(app)`),
`docker inspect cafe --format '{{.Config.User}}'`, `docker history cafe-katalog`.

## Menjalankan tanpa Docker (lokal)
```bash
pip install -r requirements.txt
export SECRET_KEY=... ADMIN_PASSWORD=... USER_PASSWORD=...   # Windows PowerShell: $env:SECRET_KEY="..."
python app.py                                               # http://127.0.0.1:5000
```

## Pengujian otomatis
```bash
python -m unittest discover -s tests -v
```
Mencakup: login benar/salah, user ditolak ke `/admin` (403), secret tidak ada di source, Dockerfile non-root,
CRUD admin, proteksi CSRF, rate limit login, security header.

## Security control yang diterapkan
| Area | Implementasi |
|---|---|
| Authentication | Login username/password, hash `scrypt` (Werkzeug), session cookie HttpOnly + SameSite |
| Authorization/RBAC | Role `admin` & `user`; role dicek ulang ke database tiap request ke `/admin*` |
| Least privilege | User biasa hanya read-only; container jalan sebagai UID 10001; `cap_drop: ALL` |
| Secret management | `SECRET_KEY` & password akun dari environment variable / `.env` (tidak di-commit, tidak masuk image) |
| Container security | `python:3.12-slim`, non-root, `.dockerignore`, dependency di-pin, HEALTHCHECK, read-only FS |
| Lainnya | CSRF token, rate limit login, validasi input + query parametrized (anti SQL injection), autoescape Jinja (anti XSS), CSP & security header, audit log |

## Security Audit Matrix (contoh untuk laporan)
| No | Asset | Threat | Vulnerability | Risk | Security Control | Status |
|---|---|---|---|---|---|---|
| 1 | Akun user/admin | Credential theft / brute force | Tidak ada pembatasan login | High | Hash password + rate limit login | Fixed |
| 2 | Data menu | Perubahan data tanpa izin | Semua user punya akses sama | High | RBAC admin/user | Fixed |
| 3 | Source code & image | Secret leakage | Password/SECRET_KEY di-hardcode | High | Environment variable, `.env` di-ignore | Fixed |
| 4 | Container | Privilege escalation | Berjalan sebagai root | Medium | User non-root, cap_drop, no-new-privileges | Fixed |
| 5 | Form admin | CSRF | Request POST tanpa verifikasi | Medium | CSRF token | Fixed |
| 6 | Database | SQL injection | Query string concatenation | High | Query parametrized + validasi input | Fixed |
| 7 | Aktivitas sistem | Aktivitas mencurigakan tak terdeteksi | Tidak ada log | Medium | Audit log (DB + stdout) | Fixed |

## Catatan keterbatasan (untuk Bab 7)
Tidak ada MFA, HTTPS belum diaktifkan (pakai reverse proxy + `COOKIE_SECURE=1` di production),
rate limit tersimpan di memori per proses, dan tidak ada vulnerability scan otomatis
(bisa ditambah `docker scout cves cafe-katalog` atau `trivy image cafe-katalog`).
