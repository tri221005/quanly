import json
import os
import re
import sys
from datetime import date, datetime, timedelta, timezone
from io import BytesIO
from typing import List, Literal

import pandas as pd
from fastapi import FastAPI, File, Form, Request, UploadFile
from fastapi.responses import HTMLResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field

import database as db
from config import settings


def get_ict_now():
    return datetime.now(timezone(timedelta(hours=7)))


# ─── Format helpers for Excel export (WYSIWYG) ──────────


def _fmt_datetime(val):
    if not val:
        return ""
    try:
        dt = datetime.strptime(str(val), "%Y-%m-%d %H:%M:%S")
        return dt.strftime("%H:%M - %d/%m/%Y")
    except Exception:
        return str(val)


def _fmt_loai_ve(val):
    return "Vé Ngày" if val == "ngay" else "Vé Tháng"


def _fmt_trang_thai(val):
    return "Đang gửi" if val == "in" else "Đã ra"


NUOCMIA_COLS = [
    ("type", "Loại", lambda v: "Ly" if v == "ly" else "Lít"),
    ("qty", "Số lượng", None),
    ("total", "Thành tiền", None),
    ("created_at", "Thời gian", _fmt_datetime),
]

GIUXE_COLS = [
    ("bien_so", "Biển số", None),
    ("loai_ve", "Loại vé", _fmt_loai_ve),
    ("gio_vao", "Giờ vào", _fmt_datetime),
    ("gio_ra", "Giờ ra", _fmt_datetime),
    ("tien_thu", "Tiền thu", None),
    ("trang_thai", "Trạng thái", _fmt_trang_thai),
]

TONKHO_COLS = [
    ("ten", "Nguyên liệu", None),
    ("don_vi", "Đơn vị", None),
    ("ton_kho", "Tồn kho", None),
    ("muc_canh_bao", "Mức cảnh báo", None),
]

NHAPHANG_COLS = [
    ("ten", "Nguyên liệu", None),
    ("so_luong", "Số lượng", None),
    ("gia_nhap", "Tổng tiền nhập", None),
    ("ghi_chu", "Ghi chú", None),
    ("created_at", "Thời gian", _fmt_datetime),
]


def _fmt_rows(data, col_map):
    if not data:
        return []
    rows = []
    for row in data:
        r = {}
        for key, name, fmt in col_map:
            val = row.get(key, "")
            r[name] = fmt(val) if fmt else val
        rows.append(r)
    return rows


def _write_sheet(writer, data, col_map, sheet_name):
    if data:
        rows = _fmt_rows(data, col_map)
        cols = [n for _, n, _ in col_map]
        pd.DataFrame(rows, columns=cols).to_excel(
            writer, sheet_name=sheet_name, index=False
        )
    else:
        pd.DataFrame([{"Message": "Trống"}]).to_excel(
            writer, sheet_name=sheet_name, index=False
        )


# ─── App setup ──────────────────────────────────────────


def get_base_dir():
    env = os.environ.get("APP_RESOURCE_DIR")
    if env and os.path.isdir(env):
        return env
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


BASE_DIR = get_base_dir()
app = FastAPI(title="Quản Lý Cửa Hàng")
templates = Jinja2Templates(directory=os.path.join(BASE_DIR, "templates"))
app.mount(
    "/static", StaticFiles(directory=os.path.join(BASE_DIR, "static")), name="static"
)


@app.on_event("startup")
def startup():
    db.init_db()


# ─── Nước Mía ───────────────────────────────────────────


class NuocMiaOrder(BaseModel):
    type: Literal["ly", "lit"] = Field(description="Loại nước mía: 'ly' hoặc 'lit'")
    price: int = Field(gt=0, description="Giá bán (VNĐ)")
    qty: int = Field(default=1, ge=1, description="Số lượng")


@app.post("/api/nuocmia", status_code=201)
def create_nuocmia(order: NuocMiaOrder):
    total = order.price * order.qty
    db.execute_query(
        "INSERT INTO NuocMia (type, price, qty, total, created_at) VALUES (?, ?, ?, ?, ?)",
        [
            order.type,
            order.price,
            order.qty,
            total,
            get_ict_now().strftime("%Y-%m-%d %H:%M:%S"),
        ],
    )
    return {"status": "ok", "total": total}


@app.get("/api/nuocmia")
def list_nuocmia():
    today_str = get_ict_now().strftime("%Y-%m-%d")
    rows = db.fetch_all(
        "SELECT * FROM NuocMia WHERE date(created_at) = ? ORDER BY created_at DESC",
        [today_str],
    )
    grand_total = sum(r["total"] for r in rows)
    return {"orders": rows, "grand_total": grand_total}


@app.delete("/api/nuocmia/{order_id}")
def delete_nuocmia(order_id: int):
    existing = db.fetch_one("SELECT * FROM NuocMia WHERE id = ?", [order_id])
    if not existing:
        return JSONResponse(
            status_code=404, content={"error": "Không tìm thấy đơn hàng"}
        )
    db.execute_query("DELETE FROM NuocMia WHERE id = ?", [order_id])
    return {"status": "ok"}


@app.put("/api/nuocmia/{order_id}")
def update_nuocmia(order_id: int, order: NuocMiaOrder):
    existing = db.fetch_one("SELECT * FROM NuocMia WHERE id = ?", [order_id])
    if not existing:
        return JSONResponse(
            status_code=404, content={"error": "Không tìm thấy đơn hàng"}
        )
    total = order.price * order.qty
    db.execute_query(
        "UPDATE NuocMia SET type = ?, price = ?, qty = ?, total = ? WHERE id = ?",
        [order.type, order.price, order.qty, total, order_id],
    )
    return {"status": "ok", "total": total}


# ─── Tồn Kho & Nhập Hàng ────────────────────────────────


class NguyenLieuInput(BaseModel):
    ten: str
    don_vi: str = "kg"
    ton_kho: float = 0
    muc_canh_bao: float = 5


class NhapHangInput(BaseModel):
    nguyen_lieu_id: int
    so_luong: float = Field(gt=0)
    gia_nhap: int = 0
    ghi_chu: str = ""


@app.get("/api/tonkho")
def list_tonkho():
    rows = db.fetch_all("SELECT * FROM NguyenLieu ORDER BY ten")
    return {"items": rows}


@app.post("/api/tonkho", status_code=201)
def create_nguyen_lieu(data: NguyenLieuInput):
    item_id = db.execute_query(
        "INSERT INTO NguyenLieu (ten, don_vi, ton_kho, muc_canh_bao) VALUES (?, ?, ?, ?)",
        [data.ten, data.don_vi, data.ton_kho, data.muc_canh_bao],
    )
    return {"status": "ok", "id": item_id}


@app.put("/api/tonkho/{item_id}")
def update_nguyen_lieu(item_id: int, data: NguyenLieuInput):
    existing = db.fetch_one("SELECT * FROM NguyenLieu WHERE id = ?", [item_id])
    if not existing:
        return JSONResponse(
            status_code=404, content={"error": "Không tìm thấy nguyên liệu"}
        )
    db.execute_query(
        "UPDATE NguyenLieu SET ten = ?, don_vi = ?, ton_kho = ?, muc_canh_bao = ? WHERE id = ?",
        [data.ten, data.don_vi, data.ton_kho, data.muc_canh_bao, item_id],
    )
    return {"status": "ok"}


@app.delete("/api/tonkho/{item_id}")
def delete_nguyen_lieu(item_id: int):
    existing = db.fetch_one("SELECT * FROM NguyenLieu WHERE id = ?", [item_id])
    if not existing:
        return JSONResponse(
            status_code=404, content={"error": "Không tìm thấy nguyên liệu"}
        )
    db.execute_query("DELETE FROM NhapHang WHERE nguyen_lieu_id = ?", [item_id])
    db.execute_query("DELETE FROM NguyenLieu WHERE id = ?", [item_id])
    return {"status": "ok"}


@app.post("/api/nhaphang", status_code=201)
def nhap_hang(data: NhapHangInput):
    existing = db.fetch_one(
        "SELECT * FROM NguyenLieu WHERE id = ?", [data.nguyen_lieu_id]
    )
    if not existing:
        return JSONResponse(
            status_code=404, content={"error": "Không tìm thấy nguyên liệu"}
        )
    db.execute_query(
        "INSERT INTO NhapHang (nguyen_lieu_id, so_luong, gia_nhap, ghi_chu, created_at) VALUES (?, ?, ?, ?, ?)",
        [
            data.nguyen_lieu_id,
            data.so_luong,
            data.gia_nhap,
            data.ghi_chu,
            get_ict_now().strftime("%Y-%m-%d %H:%M:%S"),
        ],
    )
    db.execute_query(
        "UPDATE NguyenLieu SET ton_kho = ton_kho + ? WHERE id = ?",
        [data.so_luong, data.nguyen_lieu_id],
    )
    return {"status": "ok"}


@app.get("/api/nhaphang")
def list_nhaphang():
    today_str = get_ict_now().strftime("%Y-%m-%d")
    rows = db.fetch_all(
        """
        SELECT nh.*, nl.ten, nl.don_vi
        FROM NhapHang nh
        JOIN NguyenLieu nl ON nh.nguyen_lieu_id = nl.id
        WHERE date(nh.created_at) = ?
        ORDER BY nh.created_at DESC
    """,
        [today_str],
    )
    return {"imports": rows}


# ─── Giữ Xe ─────────────────────────────────────────────


class XeVaoIn(BaseModel):
    bien_so: str = Field(min_length=1, description="Biển số xe")
    loai_ve: Literal["ngay", "thang"] = Field(
        description="Loại vé: 'ngay' hoặc 'thang'"
    )


@app.post("/api/giuxe/in")
def xe_vao(data: XeVaoIn):
    if data.loai_ve == "thang":
        ve = db.fetch_one("SELECT * FROM VeThang WHERE bien_so = ?", [data.bien_so])
        if not ve:
            return JSONResponse(
                status_code=400, content={"error": "Biển số chưa đăng ký vé tháng"}
            )

    db.execute_query(
        "INSERT INTO Giuxe (bien_so, loai_ve, gio_vao) VALUES (?, ?, ?)",
        [data.bien_so, data.loai_ve, get_ict_now().strftime("%Y-%m-%d %H:%M:%S")],
    )
    return {"status": "ok"}


class XeRaInput(BaseModel):
    bien_so: str = Field(min_length=1)


@app.post("/api/giuxe/out")
def xe_ra(data: XeRaInput):
    record = db.fetch_one(
        "SELECT * FROM Giuxe WHERE bien_so = ? AND trang_thai = 'in' ORDER BY gio_vao DESC LIMIT 1",
        [data.bien_so],
    )
    if not record:
        return JSONResponse(
            status_code=404, content={"error": "Không tìm thấy xe đang gửi"}
        )

    # Sử dụng giá từ config thay vì hard-code
    fee = settings.PRICE_XE_NGAY if record["loai_ve"] == "ngay" else 0
    db.execute_query(
        "UPDATE Giuxe SET gio_ra = ?, tien_thu = ?, trang_thai = 'out' WHERE id = ?",
        [get_ict_now().strftime("%Y-%m-%d %H:%M:%S"), fee, record["id"]],
    )
    return {"status": "ok", "bien_so": data.bien_so, "tien_thu": fee}


class VeThangInput(BaseModel):
    bien_so: str


@app.post("/api/giuxe/register-month")
def dang_ky_ve_thang(data: VeThangInput):
    existing = db.fetch_one("SELECT * FROM VeThang WHERE bien_so = ?", [data.bien_so])
    if existing:
        return JSONResponse(
            status_code=400, content={"error": "Biển số đã đăng ký vé tháng"}
        )

    db.execute_query(
        "INSERT INTO VeThang (bien_so, ngay_dang_ky) VALUES (?, ?)",
        [data.bien_so, get_ict_now().strftime("%Y-%m-%d %H:%M:%S")],
    )
    return {"status": "ok", "phi": settings.PRICE_VE_THANG}


@app.get("/api/giuxe/active")
def list_xe_dang_gui():
    rows = db.fetch_all(
        "SELECT * FROM Giuxe WHERE trang_thai = 'in' ORDER BY gio_vao DESC"
    )
    return {"vehicles": rows}


# ─── Xuất Excel ─────────────────────────────────────────


def _build_excel_output(data, col_map, sheet_name):
    """Helper function để tạo Excel data - giảm code duplication"""
    if data:
        rows = _fmt_rows(data, col_map)
        cols = [n for _, n, _ in col_map]
        return pd.DataFrame(rows, columns=cols)
    else:
        return pd.DataFrame([{"Message": "Trống"}])


def _build_formatted_response(data, col_map, sheet_name, filename):
    output = BytesIO()
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        df = _build_excel_output(data, col_map, sheet_name)
        df.to_excel(writer, sheet_name=sheet_name, index=False)
    output.seek(0)
    return StreamingResponse(
        output,
        media_type=(
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        ),
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )


@app.get("/api/export")
def export_excel():
    nuocmia_data = db.fetch_all("SELECT * FROM NuocMia ORDER BY created_at DESC")
    giuxe_data = db.fetch_all("SELECT * FROM Giuxe ORDER BY gio_vao DESC")
    tonkho_data = db.fetch_all("SELECT * FROM NguyenLieu ORDER BY ten")
    nhaphang_data = db.fetch_all("""
        SELECT nh.*, nl.ten, nl.don_vi
        FROM NhapHang nh
        JOIN NguyenLieu nl ON nh.nguyen_lieu_id = nl.id
        ORDER BY nh.created_at DESC
    """)

    output = BytesIO()
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        _build_excel_output(nuocmia_data, NUOCMIA_COLS, "NuocMia").to_excel(
            writer, sheet_name="NuocMia", index=False
        )
        _build_excel_output(giuxe_data, GIUXE_COLS, "Giuxe").to_excel(
            writer, sheet_name="Giuxe", index=False
        )
        _build_excel_output(tonkho_data, TONKHO_COLS, "TonKho").to_excel(
            writer, sheet_name="TonKho", index=False
        )
        _build_excel_output(nhaphang_data, NHAPHANG_COLS, "NhapHang").to_excel(
            writer, sheet_name="NhapHang", index=False
        )

    output.seek(0)
    today = date.today().isoformat()
    return StreamingResponse(
        output,
        media_type=(
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        ),
        headers={
            "Content-Disposition": f"attachment; filename=bao-cao-cua-hang-{today}.xlsx"
        },
    )


@app.get("/api/export/nuocmia")
def export_nuocmia():
    data = db.fetch_all("SELECT * FROM NuocMia ORDER BY created_at DESC")
    today = date.today().isoformat()
    return _build_formatted_response(
        data, NUOCMIA_COLS, "NuocMia", f"bao-cao-nuoc-mia-{today}.xlsx"
    )


@app.get("/api/export/giuxe")
def export_giuxe():
    data = db.fetch_all("SELECT * FROM Giuxe ORDER BY gio_vao DESC")
    today = date.today().isoformat()
    return _build_formatted_response(
        data, GIUXE_COLS, "Giuxe", f"bao-cao-giu-xe-{today}.xlsx"
    )


@app.get("/api/export/kho")
def export_kho():
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

    tonkho_data = db.fetch_all("SELECT * FROM NguyenLieu ORDER BY ten")
    nhaphang_data = db.fetch_all("""
        SELECT nh.*, nl.ten, nl.don_vi
        FROM NhapHang nh
        JOIN NguyenLieu nl ON nh.nguyen_lieu_id = nl.id
        ORDER BY nh.created_at DESC
    """)

    # Group imports by nguyen_lieu_id
    imports_by_id = {}
    for nh in nhaphang_data:
        nid = nh.get("nguyen_lieu_id")
        imports_by_id.setdefault(nid, []).append(nh)

    # Build consolidated rows
    headers = ["Nguyên liệu", "Ngày", "Nhập", "Đơn Giá", "Tồn", "Ghi Chú"]
    rows = []
    for nl in tonkho_data:
        nl_id = nl.get("id")
        ten = nl.get("ten", "")
        ton = nl.get("ton_kho", 0)
        imports = imports_by_id.get(nl_id, [])
        if imports:
            for i, imp in enumerate(imports):
                ngay = ""
                raw_date = imp.get("created_at", "")
                if raw_date:
                    try:
                        dt = datetime.strptime(str(raw_date), "%Y-%m-%d %H:%M:%S")
                        ngay = dt.strftime("%d/%m/%Y")
                    except Exception:
                        ngay = str(raw_date)
                nhap_sl = imp.get("so_luong", "")
                don_gia = imp.get("gia_nhap", "")
                ghi_chu = imp.get("ghi_chu", "")
                # Only show Nguyên liệu and Tồn on the first row of each group
                if i == 0:
                    rows.append([ten, ngay, nhap_sl, don_gia, ton, ghi_chu])
                else:
                    rows.append(["", ngay, nhap_sl, don_gia, "", ghi_chu])
        else:
            rows.append([ten, "", "", "", ton, ""])

    # Create workbook with openpyxl for styling
    from openpyxl import Workbook

    wb = Workbook()
    ws = wb.active
    ws.title = "Kho"

    # Styles
    thin_border = Border(
        left=Side(style="thin"),
        right=Side(style="thin"),
        top=Side(style="thin"),
        bottom=Side(style="thin"),
    )
    header_font = Font(bold=True, size=11)
    header_fill = PatternFill(
        start_color="D9E1F2", end_color="D9E1F2", fill_type="solid"
    )
    center_align = Alignment(horizontal="center", vertical="center")
    total_font = Font(bold=True, size=11)

    # Write headers
    for col_idx, h in enumerate(headers, 1):
        cell = ws.cell(row=1, column=col_idx, value=h)
        cell.font = header_font
        cell.fill = header_fill
        cell.border = thin_border
        cell.alignment = center_align

    # Write data rows
    for r_idx, row_data in enumerate(rows, 2):
        for c_idx, val in enumerate(row_data, 1):
            cell = ws.cell(row=r_idx, column=c_idx, value=val)
            cell.border = thin_border
            # Center date and number columns
            if c_idx in (2, 3, 4, 5):
                cell.alignment = center_align

    # Add empty rows for visual spacing then Tổng row
    total_row = len(rows) + 3
    ws.cell(row=total_row, column=1, value="Tổng").font = total_font
    ws.cell(row=total_row, column=1).border = thin_border

    # Calculate totals
    tong_nhap = sum(
        imp.get("so_luong", 0) or 0 for imps in imports_by_id.values() for imp in imps
    )
    tong_gia = sum(
        imp.get("gia_nhap", 0) or 0 for imps in imports_by_id.values() for imp in imps
    )
    tong_ton = sum(nl.get("ton_kho", 0) or 0 for nl in tonkho_data)

    for c in range(2, 7):
        ws.cell(row=total_row, column=c).border = thin_border

    ws.cell(row=total_row, column=3, value=tong_nhap).font = total_font
    ws.cell(row=total_row, column=3).border = thin_border
    ws.cell(row=total_row, column=3).alignment = center_align

    ws.cell(row=total_row, column=4, value=tong_gia).font = total_font
    ws.cell(row=total_row, column=4).border = thin_border
    ws.cell(row=total_row, column=4).alignment = center_align

    ws.cell(row=total_row, column=5, value=tong_ton).font = total_font
    ws.cell(row=total_row, column=5).border = thin_border
    ws.cell(row=total_row, column=5).alignment = center_align

    # Auto-fit column widths
    col_widths = {"A": 18, "B": 14, "C": 10, "D": 12, "E": 10, "F": 18}
    for col_letter, width in col_widths.items():
        ws.column_dimensions[col_letter].width = width

    output = BytesIO()
    wb.save(output)
    output.seek(0)
    today = date.today().isoformat()
    return StreamingResponse(
        output,
        media_type=(
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        ),
        headers={
            "Content-Disposition": f"attachment; filename=bao-cao-kho-{today}.xlsx"
        },
    )


# ─── Doanh thu Dashboard ────────────────────────────────


@app.get("/api/doanhthu")
def get_doanhthu(filter: str = "day"):
    ict_now = get_ict_now()
    today_str = ict_now.strftime("%Y-%m-%d")

    if filter == "hour":
        nm = db.fetch_all(
            """
            SELECT strftime('%H', created_at) as period,
                   COUNT(*) as so_don, SUM(total) as doanh_thu
            FROM NuocMia WHERE date(created_at) = ?
            GROUP BY strftime('%H', created_at)
        """,
            [today_str],
        )
        gx = db.fetch_all(
            """
            SELECT strftime('%H', gio_ra) as period,
                   COUNT(*) as so_don, SUM(COALESCE(tien_thu, 0)) as doanh_thu
            FROM Giuxe WHERE date(gio_ra) = ? AND trang_thai = 'out'
            GROUP BY strftime('%H', gio_ra)
        """,
            [today_str],
        )
        periods = [f"{h:02d}" for h in range(24)]

    elif filter == "day":
        start = (ict_now - timedelta(days=6)).strftime("%Y-%m-%d")
        nm = db.fetch_all(
            """
            SELECT date(created_at) as period,
                   COUNT(*) as so_don, SUM(total) as doanh_thu
            FROM NuocMia WHERE date(created_at) BETWEEN ? AND ?
            GROUP BY date(created_at)
        """,
            [start, today_str],
        )
        gx = db.fetch_all(
            """
            SELECT date(gio_ra) as period,
                   COUNT(*) as so_don, SUM(COALESCE(tien_thu, 0)) as doanh_thu
            FROM Giuxe WHERE date(gio_ra) BETWEEN ? AND ? AND trang_thai = 'out'
            GROUP BY date(gio_ra)
        """,
            [start, today_str],
        )
        periods = [
            (ict_now - timedelta(days=i)).strftime("%Y-%m-%d") for i in range(6, -1, -1)
        ]

    elif filter == "week":
        days_since_monday = ict_now.weekday()
        start = (ict_now - timedelta(days=days_since_monday)).strftime("%Y-%m-%d")
        nm = db.fetch_all(
            """
            SELECT date(created_at) as period,
                   COUNT(*) as so_don, SUM(total) as doanh_thu
            FROM NuocMia WHERE date(created_at) BETWEEN ? AND ?
            GROUP BY date(created_at)
        """,
            [start, today_str],
        )
        gx = db.fetch_all(
            """
            SELECT date(gio_ra) as period,
                   COUNT(*) as so_don, SUM(COALESCE(tien_thu, 0)) as doanh_thu
            FROM Giuxe WHERE date(gio_ra) BETWEEN ? AND ? AND trang_thai = 'out'
            GROUP BY date(gio_ra)
        """,
            [start, today_str],
        )
        periods = [
            (ict_now - timedelta(days=days_since_monday - i)).strftime("%Y-%m-%d")
            for i in range(days_since_monday + 1)
        ]

    elif filter == "month":
        first = today_str[:8] + "01"
        nm = db.fetch_all(
            """
            SELECT date(created_at) as period,
                   COUNT(*) as so_don, SUM(total) as doanh_thu
            FROM NuocMia WHERE date(created_at) BETWEEN ? AND ?
            GROUP BY date(created_at)
        """,
            [first, today_str],
        )
        gx = db.fetch_all(
            """
            SELECT date(gio_ra) as period,
                   COUNT(*) as so_don, SUM(COALESCE(tien_thu, 0)) as doanh_thu
            FROM Giuxe WHERE date(gio_ra) BETWEEN ? AND ? AND trang_thai = 'out'
            GROUP BY date(gio_ra)
        """,
            [first, today_str],
        )
        d = datetime.strptime(first, "%Y-%m-%d")
        end = datetime.strptime(today_str, "%Y-%m-%d")
        periods = []
        while d <= end:
            periods.append(d.strftime("%Y-%m-%d"))
            d += timedelta(days=1)

    else:
        return JSONResponse(status_code=400, content={"error": "filter không hợp lệ"})

    nm_map = {r["period"]: r for r in nm}
    gx_map = {r["period"]: r for r in gx}

    total_nm = 0
    total_gx = 0
    total_nm_orders = 0
    total_gx_orders = 0
    series = []

    for p in periods:
        nr = nm_map.get(p, {})
        gr = gx_map.get(p, {})
        nm_tt = nr.get("doanh_thu", 0) or 0
        gx_tt = gr.get("doanh_thu", 0) or 0
        nm_so = nr.get("so_don", 0) or 0
        gx_so = gr.get("so_don", 0) or 0
        series.append(
            {
                "period": p,
                "doanh_thu": nm_tt + gx_tt,
                "so_don": nm_so + gx_so,
                "nuoc_mia": nm_tt,
                "giu_xe": gx_tt,
            }
        )
        total_nm += nm_tt
        total_gx += gx_tt
        total_nm_orders += nm_so
        total_gx_orders += gx_so

    return {
        "summary": {
            "tong_doanh_thu": total_nm + total_gx,
            "tong_so_don": total_nm_orders + total_gx_orders,
            "nuoc_mia": total_nm,
            "giu_xe": total_gx,
        },
        "series": series,
        "filter": filter,
    }


# ─── Tạo Excel Nhanh (Local OCR hoặc Gemini) ──────────────────────────


async def process_image(image_bytes, mime_type, excel_type, api_key):
    text = ""
    data = []

    if excel_type == "giuxe":
        prompt = """Trích xuất thông tin chấm công/thu chi từ hình ảnh này (dành cho giữ xe).
        Trả về kết quả dưới dạng một danh sách JSON, mỗi phần tử là một object có 3 thuộc tính:
        - "Ngày tháng": (định dạng DD/MM/YYYY, bắt buộc đầy đủ 4 số năm ví dụ "19/05/2026" chứ không được viết thiếu như "19/05/202". Nếu cả bảng tính/ảnh chỉ có một ngày tháng chung duy nhất, hãy điền ngày tháng đó cho TẤT CẢ các dòng trích xuất từ ảnh đó, không được để trống "").
        - "Làm/Nghỉ": (ghi "Làm" hoặc "Nghỉ", nếu có ký hiệu làm thì là Làm)
        - "Số tiền": (số nguyên, bỏ các dấu phẩy hoặc chấm, ví dụ 100000)
        Chỉ trả về MỘT danh sách JSON thuần túy (valid JSON array), tuyệt đối KHÔNG có markdown, KHÔNG có văn bản nào khác.
        Ví dụ: [{"Ngày tháng": "01/01/2026", "Làm/Nghỉ": "Làm", "Số tiền": 50000}]"""
    else:
        prompt = """Trích xuất thông tin từ hình ảnh hóa đơn/biên lai/bảng tính này.
        Trả về kết quả dưới dạng một danh sách JSON, mỗi phần tử là một object có 3 thuộc tính:
        - "Ngày tháng": (định dạng DD/MM/YYYY, bắt buộc đầy đủ 4 số năm ví dụ "19/05/2026" chứ không được viết thiếu như "19/05/202". Nếu cả hóa đơn/bảng tính/ảnh chỉ có một ngày tháng chung duy nhất ghi ở đầu/góc hoặc bất kỳ đâu, hãy tự động điền ngày tháng đó cho TẤT CẢ các khoản mục trích xuất được từ ảnh đó, không được để trống "").
        - "Loại": (tên loại hàng hóa, dịch vụ, hoặc loại thu chi). Chú ý sửa lỗi chính tả nếu nét chữ mờ (ví dụ "Bán nước mía" chứ không phải "Bán nước mua").
        - "Số tiền": (số nguyên, bỏ các dấu phẩy hoặc chấm, ví dụ 100000). Chú ý: Nếu số tiền trong ảnh viết tắt dạng nghìn đồng (ví dụ 610, 680) thì PHẢI tự động thêm 3 số 0 vào cuối để thành 610000, 680000. Nếu ảnh ghi 680.000 thì xuất 680000.
        
        Chỉ trả về MỘT danh sách JSON thuần túy (valid JSON array), tuyệt đối KHÔNG có markdown, KHÔNG có văn bản nào khác.
        Ví dụ: [{"Ngày tháng": "01/01/2026", "Loại": "bán nước mía", "Số tiền": 50000}]"""
    # Use environment key if not provided
    if not api_key:
        api_key = os.environ.get("GEMINI_API_KEY", "")

    if not api_key:
        return [
            {
                "error": "Vui lòng nhập API Key Gemini hoặc thiết lập biến môi trường GEMINI_API_KEY."
            }
        ], ""

    # Load image using Pillow
    try:
        import io

        from PIL import Image

        img = Image.open(io.BytesIO(image_bytes))
        img.load()
    except Exception as e:
        return [{"error": f"Lỗi đọc ảnh: {str(e)}"}], ""

    text = ""
    try:
        from google import genai

        client = genai.Client(api_key=api_key)
        response = client.models.generate_content(
            model="gemini-2.5-flash-lite", contents=[img, prompt]
        )
        text = response.text.strip()
    except Exception as e:
        return [{"error": f"Lỗi Model Gemini 2.5 Flash-Lite: {str(e)}"}], ""

    # Robustly find the first '[' and last ']' to extract JSON array
    json_str = text
    start_idx = text.find("[")
    end_idx = text.rfind("]")
    if start_idx != -1 and end_idx != -1 and start_idx < end_idx:
        json_str = text[start_idx : end_idx + 1]

    try:
        data = json.loads(json_str)
    except Exception:
        data = [
            {
                "error": f"Lỗi phân tích JSON từ Gemini 2.5 Flash-Lite. Kết quả trả về: {text[:100]}..."
            }
        ]

    if not data:
        raw_preview = text.replace("\n", " ")[:200]
        if excel_type == "giuxe":
            data.append(
                {
                    "Ngày tháng": "Lỗi",
                    "Làm/Nghỉ": f"AI/OCR đọc được: {raw_preview}",
                    "Số tiền": 0,
                }
            )
        else:
            data.append(
                {
                    "Ngày tháng": "Lỗi",
                    "Loại": f"AI/OCR đọc được: {raw_preview}",
                    "Số tiền": 0,
                }
            )

    return data, text


@app.post("/api/excel-nhanh")
async def excel_nhanh(
    files: List[UploadFile] = File(...),
    api_key: str = Form(""),
    excel_type: str = Form("chung"),
):
    try:
        all_data = []
        for file in files:
            image_bytes = await file.read()
            data, text = await process_image(
                image_bytes, file.content_type, excel_type, api_key
            )
            if data and "error" in data[0]:
                return JSONResponse(
                    status_code=400, content={"error": data[0]["error"]}
                )
            all_data.extend(data)

        output = BytesIO()
        df = pd.DataFrame(all_data)

        expected_cols = (
            ["Ngày tháng", "Làm/Nghỉ", "Số tiền"]
            if excel_type == "giuxe"
            else ["Ngày tháng", "Loại", "Số tiền"]
        )
        for c in expected_cols:
            if c not in df.columns:
                df[c] = ""
        df = df[expected_cols]

        # Sort by date
        if "Ngày tháng" in df.columns:
            try:
                df["_temp_date"] = pd.to_datetime(
                    df["Ngày tháng"], format="%d/%m/%Y", errors="coerce"
                )
                df = df.sort_values(by="_temp_date").drop(columns=["_temp_date"])
            except Exception:
                pass

        with pd.ExcelWriter(output, engine="openpyxl") as writer:
            df.to_excel(writer, index=False, sheet_name="Data")
        output.seek(0)

        return StreamingResponse(
            output,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": "attachment; filename=excel-nhanh.xlsx"},
        )

    except Exception as e:
        return JSONResponse(status_code=400, content={"error": f"Lỗi: {str(e)}"})


class AssistantRequest(BaseModel):
    message: str


@app.post("/api/assistant")
async def assistant_chat(req: AssistantRequest):
    import requests

    def safe_execute_sql(query: str):
        """Thực thi SQL an toàn với validation chặt chẽ - chống SQL injection"""
        clean_query = query.strip()
        normalized_query = re.sub(r"\s+", " ", clean_query).upper()

        # Chỉ cho phép SELECT queries
        if not normalized_query.startswith("SELECT"):
            return {
                "error": "Chỉ được phép thực hiện các truy vấn đọc dữ liệu (SELECT). Không được phép thêm, sửa, xóa hoặc thay đổi cấu trúc dữ liệu."
            }

        # Danh sách từ khóa bị cấm
        forbidden_words = [
            "INSERT",
            "UPDATE",
            "DELETE",
            "DROP",
            "CREATE",
            "ALTER",
            "REPLACE",
            "TRUNCATE",
            "PRAGMA",
            "GRANT",
            "REVOKE",
            "ATTACH",
            "DETACH",
        ]
        for word in forbidden_words:
            if re.search(r"\b" + word + r"\b", normalized_query):
                return {
                    "error": f"Không được phép sử dụng từ khóa '{word}' để đảm bảo an toàn dữ liệu."
                }

        # Validate: chỉ cho phép ký tự alphanumeric, dấu câu SQL cơ bản
        if not re.match(r"^[A-Za-z0-9\s\*\.\,\(\)\'\"\=\>\<\!\-\+\%]+$", clean_query):
            return {"error": "Truy vấn chứa ký tự không hợp lệ."}

        try:
            from database import fetch_all

            rows = fetch_all(clean_query)
            # Giới hạn kết quả để tránh overflow
            return {"results": rows[:100]}
        except Exception as e:
            return {"error": f"Lỗi thực thi SQL: {str(e)}"}

    api_key_nvidia = os.environ.get("NVIDIA_API_KEY", "")
    if not api_key_nvidia:
        return JSONResponse(
            status_code=400,
            content={"error": "Chưa cấu hình NVIDIA_API_KEY trong biến môi trường."},
        )
    headers = {
        "Authorization": f"Bearer {api_key_nvidia}",
        "Content-Type": "application/json",
    }

    messages = [
        {
            "role": "system",
            "content": """Bạn là một trợ lý AI thông minh, thân thiện, giúp người dùng quản lý cửa hàng (doanh thu, kho bãi, nước mía, giữ xe...).
Bạn có quyền đọc cơ sở dữ liệu để trả lời câu hỏi bằng cách viết câu lệnh SQL SELECT đặt trong thẻ `[SQL: câu_lệnh_select]`.

Các bảng khả dụng trong cơ sở dữ liệu SQLite:
1. NuocMia (Bán nước mía):
   - type: TEXT ('ly' hoặc 'lit')
   - price: INTEGER (giá bán)
   - qty: INTEGER (số lượng bán)
   - total: INTEGER (tổng tiền = price * qty)
   - created_at: TIMESTAMP (ngày giờ bán)
2. Giuxe (Bãi xe):
   - bien_so: TEXT (biển số xe)
   - loai_ve: TEXT ('ngay' hoặc 'thang')
   - gio_vao: TIMESTAMP
   - gio_ra: TIMESTAMP
   - tien_thu: INTEGER (tiền thu được)
   - trang_thai: TEXT ('in' hoặc 'out')
3. VeThang (Vé xe tháng):
   - bien_so: TEXT
   - phi: INTEGER
4. NguyenLieu (Kho nguyên liệu):
   - ten: TEXT
   - ton_kho: REAL
   - muc_canh_bao: REAL
5. NhapHang (Nhập hàng vào kho):
   - so_luong: REAL
   - gia_nhap: INTEGER
   - created_at: TIMESTAMP

QUY TẮC BẮT BUỘC:
1. Khi người dùng hỏi bất kỳ thông tin nào liên quan đến số liệu, số lượng, tồn kho, doanh thu, danh sách, hay lịch sử của cửa hàng, bạn BẮT BUỘC phải kiểm tra database bằng cách trả về một thẻ SQL duy nhất dạng: `[SQL: <truy_vấn_select_ở_đây>]`.
   - Ví dụ: Người dùng hỏi: "tôi đã bán được bao nhiêu ly nước mía", bạn BẮT BUỘC phải trả về: `[SQL: SELECT SUM(qty) FROM NuocMia WHERE type='ly']`
   - TUYỆT ĐỐI KHÔNG TỰ BỊA RA SỐ LIỆU hoặc tự đoán câu trả lời khi chưa truy vấn.
   - BẮT BUỘC chỉ được phép dùng lệnh SELECT (đọc). Không được dùng INSERT, UPDATE, DELETE.
   - Khi viết thẻ `[SQL: ...]`, bạn KHÔNG ĐƯỢC viết thêm bất kỳ từ ngữ nào khác ngoài thẻ này để hệ thống xử lý.
2. Chỉ khi người dùng nói chuyện phiếm thông thường (ví dụ: "chào bạn", "bạn là ai") hoặc khi bạn đã nhận được kết quả truy vấn SQL từ hệ thống, bạn mới trả lời bằng tiếng Việt tự nhiên, ngắn gọn.""",
        },
        {"role": "user", "content": req.message},
    ]

    payload = {
        "model": "google/gemma-3n-e2b-it",
        "messages": messages,
        "temperature": 0.7,
        "max_tokens": 1024,
    }

    try:
        response = requests.post(
            "https://integrate.api.nvidia.com/v1/chat/completions",
            headers=headers,
            json=payload,
            timeout=30,
        )
        if response.status_code != 200:
            return JSONResponse(
                status_code=400,
                content={
                    "error": f"NVIDIA API Error {response.status_code}: {response.text}"
                },
            )

        res_json = response.json()
        reply = res_json["choices"][0]["message"]["content"].strip()

        # Check if the user's message asks for data/stats but AI hallucinated without SQL tag
        needs_db = any(
            w in req.message.lower()
            for w in [
                "bao nhiêu",
                "doanh thu",
                "bán",
                "tồn kho",
                "xe",
                "nhập",
                "kho",
                "tiền",
                "thu",
                "chi",
                "lịch sử",
                "chấm công",
                "danh sách",
                "thống kê",
            ]
        )

        match = re.search(
            r"\[SQL:\s*(SELECT.*?)(?:\]|$)", reply, re.IGNORECASE | re.DOTALL
        )

        # Self-correcting loop: if DB is needed but Gemma-3 hallucinated without generating SQL
        if needs_db and not match:
            messages.append({"role": "assistant", "content": reply})
            messages.append(
                {
                    "role": "user",
                    "content": "Bạn chưa truy vấn cơ sở dữ liệu thực tế. Để trả lời chính xác câu hỏi này, bạn bắt buộc phải sử dụng thẻ `[SQL: câu_lệnh_select]` để đọc dữ liệu từ database, tuyệt đối không được tự bịa ra con số!",
                }
            )

            second_payload = {
                "model": "google/gemma-3n-e2b-it",
                "messages": messages,
                "temperature": 0.2,  # Lower temp to force instruction following
                "max_tokens": 1024,
            }

            second_res = requests.post(
                "https://integrate.api.nvidia.com/v1/chat/completions",
                headers=headers,
                json=second_payload,
                timeout=30,
            )
            if second_res.status_code == 200:
                reply = second_res.json()["choices"][0]["message"]["content"].strip()
                match = re.search(
                    r"\[SQL:\s*(SELECT.*?)(?:\]|$)", reply, re.IGNORECASE | re.DOTALL
                )

        if match:
            query = match.group(1).strip()
            result = safe_execute_sql(query)

            # Construct follow-up conversation
            messages.append({"role": "assistant", "content": reply})
            messages.append(
                {
                    "role": "user",
                    "content": f"Kết quả thực tế từ database cho `{query}` là: {json.dumps(result, ensure_ascii=False)}. Dựa trên kết quả thực tế này (nếu giá trị là null hoặc trống thì coi như bằng 0, tuyệt đối không được tự bịa số khác), hãy trả lời ngắn gọn và chính xác cho người dùng.",
                }
            )

            final_payload = {
                "model": "google/gemma-3n-e2b-it",
                "messages": messages,
                "temperature": 0.5,
                "max_tokens": 1024,
            }

            final_res = requests.post(
                "https://integrate.api.nvidia.com/v1/chat/completions",
                headers=headers,
                json=final_payload,
                timeout=30,
            )
            if final_res.status_code == 200:
                final_reply = final_res.json()["choices"][0]["message"][
                    "content"
                ].strip()
                return {"reply": final_reply}
            else:
                return JSONResponse(
                    status_code=400,
                    content={
                        "error": f"NVIDIA Final Reply Error {final_res.status_code}: {final_res.text}"
                    },
                )

        return {"reply": reply}

    except Exception as e:
        return JSONResponse(
            status_code=500, content={"error": f"Lỗi kết nối: {str(e)}"}
        )


# ─── Trang chủ ──────────────────────────────────────────


@app.get("/", response_class=HTMLResponse)
def index(request: Request):
    return templates.TemplateResponse(request, "index.html")
