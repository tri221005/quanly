import os
import sqlite3
import sys
from contextlib import contextmanager
from threading import Lock


def get_base_dir():
    env = os.environ.get("APP_DATA_DIR")
    if env and os.path.isdir(env):
        return env
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


DB_PATH = os.path.join(get_base_dir(), "quanly.db")
_db_lock = Lock()


@contextmanager
def get_db_connection():
    """Context manager cho database connection với PRAGMA optimizations"""
    conn = None
    try:
        conn = sqlite3.connect(DB_PATH, timeout=30.0)
        conn.row_factory = sqlite3.Row
        # Enable WAL mode cho better concurrency
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA synchronous=NORMAL")
        conn.execute("PRAGMA cache_size=-64000")  # 64MB cache
        conn.execute("PRAGMA temp_store=MEMORY")
        yield conn
    finally:
        if conn:
            conn.close()


def init_db():
    with get_db_connection() as conn:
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
            CREATE INDEX IF NOT EXISTS idx_nuocmia_created_at ON NuocMia(created_at);
            CREATE INDEX IF NOT EXISTS idx_nuocmia_type ON NuocMia(type);

            CREATE TABLE IF NOT EXISTS Giuxe (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                bien_so TEXT NOT NULL,
                loai_ve TEXT NOT NULL,
                gio_vao TIMESTAMP DEFAULT (datetime('now', 'localtime')),
                gio_ra TIMESTAMP,
                tien_thu INTEGER DEFAULT 0,
                trang_thai TEXT DEFAULT 'in'
            );
            CREATE INDEX IF NOT EXISTS idx_giuxe_bien_so ON Giuxe(bien_so);
            CREATE INDEX IF NOT EXISTS idx_giuxe_trang_thai ON Giuxe(trang_thai);
            CREATE INDEX IF NOT EXISTS idx_giuxe_gio_vao ON Giuxe(gio_vao);

            CREATE TABLE IF NOT EXISTS VeThang (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                bien_so TEXT NOT NULL UNIQUE,
                ngay_dang_ky TIMESTAMP DEFAULT (datetime('now', 'localtime')),
                phi INTEGER DEFAULT 100000
            );
            CREATE INDEX IF NOT EXISTS idx_vethang_bien_so ON VeThang(bien_so);

            CREATE TABLE IF NOT EXISTS NguyenLieu (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ten TEXT NOT NULL,
                don_vi TEXT NOT NULL DEFAULT 'kg',
                ton_kho REAL NOT NULL DEFAULT 0,
                muc_canh_bao REAL NOT NULL DEFAULT 5
            );
            CREATE INDEX IF NOT EXISTS idx_nguyenlieu_ten ON NguyenLieu(ten);

            CREATE TABLE IF NOT EXISTS NhapHang (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nguyen_lieu_id INTEGER NOT NULL,
                so_luong REAL NOT NULL,
                gia_nhap INTEGER NOT NULL DEFAULT 0,
                ghi_chu TEXT DEFAULT '',
                created_at TIMESTAMP DEFAULT (datetime('now', 'localtime')),
                FOREIGN KEY (nguyen_lieu_id) REFERENCES NguyenLieu(id)
            );
            CREATE INDEX IF NOT EXISTS idx_nhaphang_nguyenlieu_id ON NhapHang(nguyen_lieu_id);
            CREATE INDEX IF NOT EXISTS idx_nhaphang_created_at ON NhapHang(created_at);
        """)
        # Seed default ingredient "Mía" if table is empty
        cursor.execute("SELECT COUNT(*) FROM NguyenLieu")
        if cursor.fetchone()[0] == 0:
            cursor.execute(
                "INSERT INTO NguyenLieu (ten, don_vi, ton_kho, muc_canh_bao) VALUES (?, ?, ?, ?)",
                ("Mía", "kg", 0, 5),
            )
        conn.commit()


def execute_query(query, params=None):
    with get_db_connection() as conn:
        cursor = conn.cursor()
        if params:
            cursor.execute(query, params)
        else:
            cursor.execute(query)
        conn.commit()
        last_id = cursor.lastrowid
        return last_id


def fetch_all(query, params=None):
    with get_db_connection() as conn:
        cursor = conn.cursor()
        if params:
            cursor.execute(query, params)
        else:
            cursor.execute(query)
        rows = [dict(row) for row in cursor.fetchall()]
        return rows


def fetch_one(query, params=None):
    with get_db_connection() as conn:
        cursor = conn.cursor()
        if params:
            cursor.execute(query, params)
        else:
            cursor.execute(query)
        row = cursor.fetchone()
        return dict(row) if row else None


def fetch_scalar(query, params=None):
    """Fetch single value (COUNT, SUM, etc.) efficiently"""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        if params:
            cursor.execute(query, params)
        else:
            cursor.execute(query)
        result = cursor.fetchone()
        return result[0] if result else None
