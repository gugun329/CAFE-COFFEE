"""Katalog Cafe Coffee - aplikasi Flask sederhana dengan login, RBAC, dan SQLite.

Semua secret (SECRET_KEY, password akun awal) dibaca dari environment variable,
tidak ada credential yang ditulis langsung di source code.
"""
import hmac
import logging
import os
import re
import secrets
import sqlite3
import time
from functools import wraps

from flask import (Flask, abort, flash, g, redirect, render_template, request,
                   session, url_for)
from werkzeug.security import check_password_hash, generate_password_hash

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.environ.get("DATABASE_PATH", os.path.join(BASE_DIR, "data", "cafe.db"))
IMG_DIR = os.path.join(BASE_DIR, "static", "img")

CATEGORIES = ("Coffee", "Non Coffee")
CATEGORY_NOTES = {"Coffee": "Extra shot +5K", "Non Coffee": "Fresh & delightful"}

SEED_MENU = [
    ("Espresso", "Coffee", 18000, "espresso.svg"),
    ("Americano", "Coffee", 22000, "americano.svg"),
    ("Cappuccino", "Coffee", 28000, "cappuccino.svg"),
    ("Latte", "Coffee", 30000, "latte.svg"),
    ("Caramel Macchiato", "Coffee", 32000, "caramel-macchiato.svg"),
    ("Mocha", "Coffee", 32000, "mocha.svg"),
    ("Chocolate", "Non Coffee", 28000, "chocolate.svg"),
    ("Matcha Latte", "Non Coffee", 30000, "matcha-latte.svg"),
    ("Red Velvet", "Non Coffee", 30000, "red-velvet.svg"),
    ("Taro Latte", "Non Coffee", 30000, "taro-latte.svg"),
    ("Lemon Tea", "Non Coffee", 25000, "lemon-tea.svg"),
    ("Lychee Tea", "Non Coffee", 25000, "lychee-tea.svg"),
]

MAX_FAILED = 5          # percobaan login gagal
LOCK_SECONDS = 300      # per IP, dalam jendela waktu ini
_failed = {}            # ip -> [timestamp, ...]


def require_env(name):
    value = os.environ.get(name)
    if not value:
        raise RuntimeError(
            f"Environment variable {name} wajib diisi (lihat .env.example)."
        )
    return value


app = Flask(__name__)
app.config.update(
    SECRET_KEY=require_env("SECRET_KEY"),
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=os.environ.get("COOKIE_SECURE", "0") == "1",
    PERMANENT_SESSION_LIFETIME=3600,
    MAX_CONTENT_LENGTH=64 * 1024,
)
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = app.logger


# ---------------------------------------------------------------- database
def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(_exc):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    db = sqlite3.connect(DB_PATH, timeout=15)
    db.executescript(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL CHECK (role IN ('admin', 'user'))
        );
        CREATE TABLE IF NOT EXISTS menu (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            category TEXT NOT NULL,
            price INTEGER NOT NULL,
            image TEXT NOT NULL DEFAULT 'espresso.svg'
        );
        CREATE TABLE IF NOT EXISTS audit_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ts TEXT NOT NULL DEFAULT (datetime('now')),
            username TEXT,
            ip TEXT,
            action TEXT NOT NULL,
            detail TEXT
        );
        """
    )
    if db.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0:
        db.execute(
            "INSERT OR IGNORE INTO users (username, password_hash, role) VALUES (?,?,?)",
            (os.environ.get("ADMIN_USERNAME", "admin"),
             generate_password_hash(require_env("ADMIN_PASSWORD")), "admin"),
        )
        db.execute(
            "INSERT OR IGNORE INTO users (username, password_hash, role) VALUES (?,?,?)",
            (os.environ.get("USER_USERNAME", "user"),
             generate_password_hash(require_env("USER_PASSWORD")), "user"),
        )
    if db.execute("SELECT COUNT(*) FROM menu").fetchone()[0] == 0:
        db.executemany(
            "INSERT INTO menu (name, category, price, image) VALUES (?,?,?,?)", SEED_MENU
        )
    db.commit()
    db.close()


def audit(action, detail=""):
    username = session.get("username")
    ip = request.remote_addr
    get_db().execute(
        "INSERT INTO audit_log (username, ip, action, detail) VALUES (?,?,?,?)",
        (username, ip, action, detail),
    )
    get_db().commit()
    log.info("AUDIT user=%s ip=%s action=%s %s", username, ip, action, detail)


def available_images():
    return sorted(f for f in os.listdir(IMG_DIR) if re.fullmatch(r"[a-z0-9-]+\.svg", f)
                  and f not in ("logo.svg",))


# ---------------------------------------------------------------- helpers
@app.template_filter("rupiah_k")
def rupiah_k(value):
    value = int(value)
    return f"{value // 1000}K" if value % 1000 == 0 else f"Rp {value:,}".replace(",", ".")


@app.template_filter("rupiah")
def rupiah(value):
    return "Rp " + f"{int(value):,}".replace(",", ".")


def csrf_token():
    if "csrf" not in session:
        session["csrf"] = secrets.token_hex(16)
    return session["csrf"]


app.jinja_env.globals["csrf_token"] = csrf_token
app.jinja_env.globals["CATEGORY_NOTES"] = CATEGORY_NOTES


@app.before_request
def csrf_protect():
    if request.method == "POST":
        sent = request.form.get("csrf_token", "")
        expected = session.get("csrf", "")
        if not expected or not hmac.compare_digest(sent, expected):
            abort(400, "Token CSRF tidak valid.")


@app.after_request
def security_headers(resp):
    resp.headers["Content-Security-Policy"] = (
        "default-src 'self'; img-src 'self' data:; style-src 'self'; "
        "script-src 'self'; frame-ancestors 'none'; form-action 'self'"
    )
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["X-Frame-Options"] = "DENY"
    resp.headers["Referrer-Policy"] = "same-origin"
    resp.headers["Cache-Control"] = "no-store" if session.get("username") else "public, max-age=60"
    return resp


def login_required(view):
    @wraps(view)
    def wrapped(*a, **kw):
        if "user_id" not in session:
            flash("Silakan login terlebih dahulu.", "warn")
            return redirect(url_for("login", next=request.path))
        return view(*a, **kw)
    return wrapped


def role_required(role):
    def deco(view):
        @wraps(view)
        @login_required
        def wrapped(*a, **kw):
            # Role diverifikasi ulang dari database di setiap request (zero trust).
            row = get_db().execute(
                "SELECT role FROM users WHERE id=?", (session["user_id"],)
            ).fetchone()
            if row is None or row["role"] != role:
                audit("ACCESS_DENIED", f"{request.method} {request.path}")
                abort(403)
            return view(*a, **kw)
        return wrapped
    return deco


@app.context_processor
def inject_user():
    return {"current_user": session.get("username"), "current_role": session.get("role")}


# ---------------------------------------------------------------- public pages
@app.route("/")
def index():
    q = request.args.get("q", "").strip()[:40]
    cat = request.args.get("category", "")
    sql, params = "SELECT * FROM menu WHERE 1=1", []
    if q:
        sql += " AND name LIKE ?"
        params.append(f"%{q}%")
    if cat in CATEGORIES:
        sql += " AND category=?"
        params.append(cat)
    rows = get_db().execute(sql + " ORDER BY id", params).fetchall()
    grouped = {c: [r for r in rows if r["category"] == c] for c in CATEGORIES}
    return render_template("index.html", grouped=grouped, q=q, cat=cat)


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        ip = request.remote_addr or "?"
        now = time.time()
        attempts = [t for t in _failed.get(ip, []) if now - t < LOCK_SECONDS]
        _failed[ip] = attempts
        if len(attempts) >= MAX_FAILED:
            flash("Terlalu banyak percobaan gagal. Coba lagi beberapa menit lagi.", "error")
            return render_template("login.html"), 429
        username = request.form.get("username", "").strip()[:50]
        password = request.form.get("password", "")
        user = get_db().execute(
            "SELECT * FROM users WHERE username=?", (username,)
        ).fetchone()
        if user and check_password_hash(user["password_hash"], password):
            _failed.pop(ip, None)
            session.clear()
            session.permanent = True
            session.update(user_id=user["id"], username=user["username"], role=user["role"])
            audit("LOGIN_OK")
            nxt = request.args.get("next", "")
            if not (nxt.startswith("/") and not nxt.startswith("//")):
                nxt = url_for("dashboard")
            return redirect(nxt)
        _failed.setdefault(ip, []).append(now)
        session["username"] = None
        audit("LOGIN_FAILED", f"username={username}")
        session.pop("username", None)
        flash("Username atau password salah.", "error")
        return render_template("login.html"), 401
    return render_template("login.html")


@app.route("/logout", methods=["POST"])
def logout():
    if "username" in session:
        audit("LOGOUT")
    session.clear()
    flash("Anda sudah logout.", "ok")
    return redirect(url_for("index"))


# ---------------------------------------------------------------- user area
@app.route("/dashboard")
@login_required
def dashboard():
    db = get_db()
    stats = {
        "total": db.execute("SELECT COUNT(*) FROM menu").fetchone()[0],
        "coffee": db.execute("SELECT COUNT(*) FROM menu WHERE category='Coffee'").fetchone()[0],
        "non": db.execute("SELECT COUNT(*) FROM menu WHERE category='Non Coffee'").fetchone()[0],
        "avg": db.execute("SELECT AVG(price) FROM menu").fetchone()[0] or 0,
    }
    items = db.execute("SELECT * FROM menu ORDER BY category, id").fetchall()
    return render_template("dashboard.html", stats=stats, items=items)


# ---------------------------------------------------------------- admin area
def parse_menu_form(form):
    name = form.get("name", "").strip()
    category = form.get("category", "")
    image = form.get("image", "")
    errors = []
    if not 1 <= len(name) <= 40:
        errors.append("Nama menu wajib diisi (maks. 40 karakter).")
    if category not in CATEGORIES:
        errors.append("Kategori tidak valid.")
    try:
        price = int(form.get("price", ""))
        if not 1000 <= price <= 500000:
            raise ValueError
    except ValueError:
        price = None
        errors.append("Harga harus angka antara 1.000 dan 500.000.")
    if image not in available_images():
        errors.append("Gambar tidak valid.")
    return {"name": name, "category": category, "price": price, "image": image}, errors


@app.route("/admin")
@role_required("admin")
def admin():
    db = get_db()
    items = db.execute("SELECT * FROM menu ORDER BY category, id").fetchall()
    logs = db.execute("SELECT * FROM audit_log ORDER BY id DESC LIMIT 15").fetchall()
    return render_template("admin.html", items=items, logs=logs)


@app.route("/admin/menu/new", methods=["GET", "POST"])
@role_required("admin")
def menu_new():
    data = {"name": "", "category": "Coffee", "price": "", "image": "espresso.svg"}
    if request.method == "POST":
        data, errors = parse_menu_form(request.form)
        if not errors:
            get_db().execute(
                "INSERT INTO menu (name, category, price, image) VALUES (?,?,?,?)",
                (data["name"], data["category"], data["price"], data["image"]),
            )
            get_db().commit()
            audit("MENU_CREATE", data["name"])
            flash("Menu berhasil ditambahkan.", "ok")
            return redirect(url_for("admin"))
        for e in errors:
            flash(e, "error")
    return render_template("menu_form.html", item=data, images=available_images(),
                           categories=CATEGORIES, title="Tambah Menu")


@app.route("/admin/menu/<int:item_id>/edit", methods=["GET", "POST"])
@role_required("admin")
def menu_edit(item_id):
    row = get_db().execute("SELECT * FROM menu WHERE id=?", (item_id,)).fetchone()
    if row is None:
        abort(404)
    data = dict(row)
    if request.method == "POST":
        data, errors = parse_menu_form(request.form)
        if not errors:
            get_db().execute(
                "UPDATE menu SET name=?, category=?, price=?, image=? WHERE id=?",
                (data["name"], data["category"], data["price"], data["image"], item_id),
            )
            get_db().commit()
            audit("MENU_UPDATE", f"id={item_id} {data['name']}")
            flash("Menu berhasil diperbarui.", "ok")
            return redirect(url_for("admin"))
        for e in errors:
            flash(e, "error")
    return render_template("menu_form.html", item=data, images=available_images(),
                           categories=CATEGORIES, title="Ubah Menu")


@app.route("/admin/menu/<int:item_id>/delete", methods=["POST"])
@role_required("admin")
def menu_delete(item_id):
    row = get_db().execute("SELECT name FROM menu WHERE id=?", (item_id,)).fetchone()
    if row is None:
        abort(404)
    get_db().execute("DELETE FROM menu WHERE id=?", (item_id,))
    get_db().commit()
    audit("MENU_DELETE", f"id={item_id} {row['name']}")
    flash("Menu dihapus.", "ok")
    return redirect(url_for("admin"))


# ---------------------------------------------------------------- errors
@app.errorhandler(403)
def forbidden(_e):
    return render_template("error.html", code=403, title="ACCESS DENIED",
                           msg="Anda tidak memiliki hak akses untuk halaman ini."), 403


@app.errorhandler(404)
def not_found(_e):
    return render_template("error.html", code=404, title="Halaman tidak ditemukan",
                           msg="Halaman yang Anda cari tidak ada."), 404


@app.errorhandler(400)
def bad_request(e):
    return render_template("error.html", code=400, title="Permintaan tidak valid",
                           msg=getattr(e, "description", "")), 400


init_db()

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
