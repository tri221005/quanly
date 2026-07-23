import sqlite3
import os
import sys


def get_base_dir():
    env = os.environ.get("APP_DATA_DIR")
    if env and os.path.isdir(env):
        return env
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


DB_PATH = os.path.join(get_base_dir(), "quanly.db")


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_db()
    cursor = conn.cursor()
    cursor.executescript("""
        CREATE TABLE IF NOT EXISTS NuocMia (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            type TEXT NOT NULL,
            price INTEGER NOT NULL,
            qty INTEGER NOT NULL DEFAULT 1,
            total INTEGER NOT NULL,
            created_at TIMESTAMP DEFAULT (datetime('now', 'localtime'))
        );

        CREATE TABLE IF NOT EXISTS Giuxe (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            bien_so TEXT NOT NULL,
            loai_ve TEXT NOT NULL,
            gio_vao TIMESTAMP DEFAULT (datetime('now', 'localtime')),
            gio_ra TIMESTAMP,
            tien_thu INTEGER DEFAULT 0,
            trang_thai TEXT DEFAULT 'in'
        );

        CREATE TABLE IF NOT EXISTS VeThang (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            bien_so TEXT NOT NULL UNIQUE,
            ngay_dang_ky TIMESTAMP DEFAULT (datetime('now', 'localtime')),
            phi INTEGER DEFAULT 100000
        );

        CREATE TABLE IF NOT EXISTS NguyenLieu (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ten TEXT NOT NULL,
            don_vi TEXT NOT NULL DEFAULT 'kg',
            ton_kho REAL NOT NULL DEFAULT 0,
            muc_canh_bao REAL NOT NULL DEFAULT 5
        );

        CREATE TABLE IF NOT EXISTS NhapHang (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nguyen_lieu_id INTEGER NOT NULL,
            so_luong REAL NOT NULL,
            gia_nhap INTEGER NOT NULL DEFAULT 0,
            ghi_chu TEXT DEFAULT '',
            created_at TIMESTAMP DEFAULT (datetime('now', 'localtime')),
            FOREIGN KEY (nguyen_lieu_id) REFERENCES NguyenLieu(id)
        );
    """)
    # Seed default ingredient "Mía" if table is empty
    cursor.execute("SELECT COUNT(*) FROM NguyenLieu")
    if cursor.fetchone()[0] == 0:
        cursor.execute(
            "INSERT INTO NguyenLieu (ten, don_vi, ton_kho, muc_canh_bao) VALUES (?, ?, ?, ?)",
            ("Mía", "kg", 0, 5),
        )
    conn.commit()
    conn.close()


def execute_query(query, params=None):
    conn = get_db()
    cursor = conn.cursor()
    if params:
        cursor.execute(query, params)
    else:
        cursor.execute(query)
    conn.commit()
    last_id = cursor.lastrowid
    conn.close()
    return last_id


def fetch_all(query, params=None):
    conn = get_db()
    cursor = conn.cursor()
    if params:
        cursor.execute(query, params)
    else:
        cursor.execute(query)
    rows = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return rows


def fetch_one(query, params=None):
    conn = get_db()
    cursor = conn.cursor()
    if params:
        cursor.execute(query, params)
    else:
        cursor.execute(query)
    row = cursor.fetchone()
    conn.close()
    return dict(row) if row else None
