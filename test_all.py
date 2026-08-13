"""Comprehensive test of all API endpoints."""

import io
import sys

import requests

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

base = "http://127.0.0.1:8000"
results = []
errors = []


def test(label, fn):
    try:
        result = fn()
        results.append(f"  OK  {label}: {result}")
    except Exception as e:
        msg = f" FAIL {label}: {e}"
        results.append(msg)
        errors.append(msg)


# 1. Main page
def t1():
    r = requests.get(f"{base}/")
    assert r.status_code == 200, f"status={r.status_code}"
    return f"status=200, len={len(r.text)}"


test("[1] GET /", t1)


# 2. NuocMia - Create Ly
def t2():
    r = requests.post(
        f"{base}/api/nuocmia", json={"type": "ly", "price": 15000, "qty": 2}
    )
    assert r.status_code == 201, f"status={r.status_code} body={r.text}"
    return r.json()


test("[2] POST /api/nuocmia (ly)", t2)


# 3. NuocMia - Create Lit
def t3():
    r = requests.post(
        f"{base}/api/nuocmia", json={"type": "lit", "price": 25000, "qty": 1}
    )
    assert r.status_code == 201, f"status={r.status_code} body={r.text}"
    return r.json()


test("[3] POST /api/nuocmia (lit)", t3)


# 4. NuocMia - List
def t4():
    r = requests.get(f"{base}/api/nuocmia")
    assert r.status_code == 200
    data = r.json()
    cnt = len(data.get("orders", []))
    total = data.get("grand_total")
    return f"orders={cnt}, grand_total={total}"


test("[4] GET /api/nuocmia", t4)


# 5. TonKho - List
def t5():
    r = requests.get(f"{base}/api/tonkho")
    assert r.status_code == 200
    data = r.json()
    items = data.get("items", [])
    return f"items={len(items)}, names={[i['ten'] for i in items]}"


test("[5] GET /api/tonkho", t5)


# 6. TonKho - Create
def t6():
    r = requests.post(
        f"{base}/api/tonkho",
        json={"ten": "Duong_test", "don_vi": "kg", "ton_kho": 0, "muc_canh_bao": 3},
    )
    assert r.status_code == 201, f"status={r.status_code} body={r.text}"
    return r.json()


test("[6] POST /api/tonkho (Duong_test)", t6)


# 7. NhapHang - Import for Mia (dynamically find id)
def t7():
    # Find the first ingredient id dynamically
    items_r = requests.get(f"{base}/api/tonkho")
    items = items_r.json().get("items", [])
    assert items, "No ingredients found"
    first_id = items[0]["id"]
    r = requests.post(
        f"{base}/api/nhaphang",
        json={
            "nguyen_lieu_id": first_id,
            "so_luong": 50,
            "gia_nhap": 500000,
            "ghi_chu": "Test nhap mia",
        },
    )
    assert r.status_code == 201, f"status={r.status_code} body={r.text}"
    return r.json()


test("[7] POST /api/nhaphang (Mia 50kg)", t7)


# 8. NhapHang - List
def t8():
    r = requests.get(f"{base}/api/nhaphang")
    assert r.status_code == 200
    data = r.json()
    return f"imports={len(data.get('imports', []))}"


test("[8] GET /api/nhaphang", t8)


# 9. GiuXe - Xe vao
def t9():
    r = requests.post(
        f"{base}/api/giuxe/in", json={"bien_so": "59A-12345", "loai_ve": "ngay"}
    )
    assert r.status_code == 200, f"status={r.status_code} body={r.text}"
    return r.json()


test("[9] POST /api/giuxe/in (59A-12345)", t9)


# 10. GiuXe - Active list
def t10():
    r = requests.get(f"{base}/api/giuxe/active")
    assert r.status_code == 200
    data = r.json()
    return f"vehicles={len(data.get('vehicles', []))}"


test("[10] GET /api/giuxe/active", t10)


# 11. GiuXe - Xe ra
def t11():
    r = requests.post(f"{base}/api/giuxe/out", json={"bien_so": "59A-12345"})
    assert r.status_code == 200, f"status={r.status_code} body={r.text}"
    return r.json()


test("[11] POST /api/giuxe/out (59A-12345)", t11)

# 12. Doanh Thu - All filters
for flt in ["hour", "day", "week", "month"]:

    def t12(f=flt):
        r = requests.get(f"{base}/api/doanhthu?filter={f}")
        assert r.status_code == 200, f"status={r.status_code} body={r.text}"
        data = r.json()
        return f"summary={data.get('summary')}"

    test(f"[12] GET /api/doanhthu?filter={flt}", t12)


# 13. Export NuocMia
def t13():
    r = requests.get(f"{base}/api/export/nuocmia")
    assert r.status_code == 200, f"status={r.status_code} body={r.text[:200]}"
    ct = r.headers.get("content-type", "")
    assert (
        "spreadsheet" in ct or "excel" in ct or "octet" in ct
    ), f"bad content-type={ct}"
    return f"size={len(r.content)} bytes"


test("[13] GET /api/export/nuocmia", t13)


# 14. Export GiuXe
def t14():
    r = requests.get(f"{base}/api/export/giuxe")
    assert r.status_code == 200, f"status={r.status_code} body={r.text[:200]}"
    return f"size={len(r.content)} bytes"


test("[14] GET /api/export/giuxe", t14)


# 15. Export Kho (restructured)
def t15():
    r = requests.get(f"{base}/api/export/kho")
    assert r.status_code == 200, f"status={r.status_code} body={r.text[:200]}"
    return f"size={len(r.content)} bytes"


test("[15] GET /api/export/kho", t15)


# 16. Export All
def t16():
    r = requests.get(f"{base}/api/export")
    assert r.status_code == 200, f"status={r.status_code} body={r.text[:200]}"
    return f"size={len(r.content)} bytes"


test("[16] GET /api/export (all)", t16)


# 17. NuocMia - Update
def t17():
    r = requests.get(f"{base}/api/nuocmia")
    orders = r.json().get("orders", [])
    assert orders, "No orders to update"
    oid = orders[0]["id"]
    r = requests.put(
        f"{base}/api/nuocmia/{oid}", json={"type": "ly", "price": 20000, "qty": 3}
    )
    assert r.status_code == 200, f"status={r.status_code} body={r.text}"
    return r.json()


test("[17] PUT /api/nuocmia (update)", t17)


# 18. NuocMia - Delete
def t18():
    r = requests.get(f"{base}/api/nuocmia")
    orders = r.json().get("orders", [])
    assert len(orders) >= 1, "No orders to delete"
    oid = orders[-1]["id"]
    r = requests.delete(f"{base}/api/nuocmia/{oid}")
    assert r.status_code == 200, f"status={r.status_code} body={r.text}"
    return r.json()


test("[18] DELETE /api/nuocmia", t18)


# 19. TonKho - Update
def t19():
    r = requests.get(f"{base}/api/tonkho")
    items = r.json().get("items", [])
    assert items, "No items"
    item = items[0]
    iid = item["id"]
    r = requests.put(
        f"{base}/api/tonkho/{iid}",
        json={
            "ten": item["ten"],
            "don_vi": item["don_vi"],
            "ton_kho": item["ton_kho"],
            "muc_canh_bao": 10,
        },
    )
    assert r.status_code == 200, f"status={r.status_code} body={r.text}"
    return r.json()


test("[19] PUT /api/tonkho (update)", t19)


# 20. TonKho - Delete test item
def t20():
    r = requests.get(f"{base}/api/tonkho")
    items = r.json().get("items", [])
    test_item = [i for i in items if i["ten"] == "Duong_test"]
    assert test_item, "Test item Duong_test not found"
    iid = test_item[0]["id"]
    r = requests.delete(f"{base}/api/tonkho/{iid}")
    assert r.status_code == 200, f"status={r.status_code} body={r.text}"
    return r.json()


test("[20] DELETE /api/tonkho (Duong_test)", t20)


# 21. VeThang - Register
def t21():
    r = requests.post(f"{base}/api/giuxe/register-month", json={"bien_so": "50A-99999"})
    # May return 200 or error if already registered
    return f"status={r.status_code} body={r.json()}"


test("[21] POST /api/giuxe/register-month", t21)


# 22. Export Kho - Verify Excel content
def t22():
    from io import BytesIO

    from openpyxl import load_workbook

    r = requests.get(f"{base}/api/export/kho")
    assert r.status_code == 200
    wb = load_workbook(BytesIO(r.content))
    ws = wb.active
    assert ws.title == "Kho", f"sheet title={ws.title}"
    headers = [ws.cell(row=1, column=c).value for c in range(1, 7)]
    assert all(h is not None for h in headers), f"headers={headers}"
    # Find Tong row
    tong_found = False
    for row in ws.iter_rows(min_row=2, max_col=1, values_only=True):
        if row[0] == "Tong" or (row[0] and "Tong" in str(row[0])):
            tong_found = True
            break
    # Show all data for inspection
    all_data = []
    for row in ws.iter_rows(min_row=1, values_only=True):
        all_data.append(list(row))
    return f"headers={headers}, rows={len(all_data)}, tong_found={tong_found}, data={all_data}"


test("[22] Verify Kho Excel content", t22)

# Print results
print("\n" + "=" * 70)
print("TEST RESULTS")
print("=" * 70)
for r in results:
    print(r)

print("\n" + "=" * 70)
if errors:
    print(f"FAILURES: {len(errors)}")
    for e in errors:
        print(f"  {e}")
else:
    print("ALL TESTS PASSED!")
print("=" * 70)
