"""Edge-case tests for QuanLy API — written FIRST (TDD RED phase)."""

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


# ── NuocMia edge cases ────────────────────────────────


def t1():
    """DELETE non-existent order → 404"""
    r = requests.delete(f"{base}/api/nuocmia/999999")
    assert r.status_code == 404, f"status={r.status_code}"
    return r.json()


test("[E1] DELETE non-existent nuocmia", t1)


def t2():
    """PUT non-existent order → 404"""
    r = requests.put(
        f"{base}/api/nuocmia/999999", json={"type": "ly", "price": 10000, "qty": 1}
    )
    assert r.status_code == 404, f"status={r.status_code} body={r.text}"
    return r.json()


test("[E2] PUT non-existent nuocmia", t2)

# ── TonKho edge cases ─────────────────────────────────


def t3():
    """DELETE non-existent ingredient → 404"""
    r = requests.delete(f"{base}/api/tonkho/999999")
    assert r.status_code == 404, f"status={r.status_code}"
    return r.json()


test("[E3] DELETE non-existent tonkho", t3)


def t4():
    """PUT non-existent ingredient → 404"""
    r = requests.put(
        f"{base}/api/tonkho/999999",
        json={"ten": "Test", "don_vi": "kg", "ton_kho": 0, "muc_canh_bao": 5},
    )
    assert r.status_code == 404, f"status={r.status_code} body={r.text}"
    return r.json()


test("[E4] PUT non-existent tonkho", t4)

# ── GiuXe edge cases ──────────────────────────────────


def t5():
    """Xe out for non-existent vehicle → 404"""
    r = requests.post(f"{base}/api/giuxe/out", json={"bien_so": "XX-99999"})
    assert r.status_code == 404, f"status={r.status_code} body={r.text}"
    return r.json()


test("[E5] Xe ra non-existent", t5)


def t6():
    """Xe in with month ticket but no registration → 400"""
    r = requests.post(
        f"{base}/api/giuxe/in", json={"bien_so": "XX-NOREG", "loai_ve": "thang"}
    )
    assert r.status_code == 400, f"status={r.status_code} body={r.text}"
    return r.json()


test("[E6] Xe vao thang khong dang ky", t6)


def t7():
    """Register month for duplicate plate → 400"""
    r = requests.post(f"{base}/api/giuxe/register-month", json={"bien_so": "50A-99999"})
    assert r.status_code == 400, f"status={r.status_code} body={r.text}"
    return r.json()


test("[E7] Register duplicate month", t7)

# ── DoanhThu edge cases ───────────────────────────────


def t8():
    """Invalid filter → 400"""
    r = requests.get(f"{base}/api/doanhthu?filter=invalid")
    assert r.status_code == 400, f"status={r.status_code} body={r.text}"
    return r.json()


test("[E8] Invalid doanhthu filter", t8)

# ── NuocMia list empty ────────────────────────────────


def t9():
    """Delete all today's orders, then list should be empty"""
    r = requests.get(f"{base}/api/nuocmia")
    orders = r.json().get("orders", [])
    for o in orders:
        requests.delete(f"{base}/api/nuocmia/{o['id']}")
    # Re-fetch after deleting all
    r2 = requests.get(f"{base}/api/nuocmia")
    data = r2.json()
    # Re-create one order for other tests
    requests.post(f"{base}/api/nuocmia", json={"type": "ly", "price": 10000, "qty": 1})
    return f"orders={len(data.get('orders', []))}, grand_total={data.get('grand_total', 0)}"


test("[E9] NuocMia list after delete all", t9)

# ── Export with empty data ────────────────────────────


def t10():
    """Export nuocmia should return valid Excel even when empty (after all deleted)"""
    r = requests.get(f"{base}/api/export/nuocmia")
    assert r.status_code == 200, f"status={r.status_code}"
    ct = r.headers.get("content-type", "")
    assert "spreadsheet" in ct or "octet" in ct, f"bad content-type={ct}"
    return f"size={len(r.content)} bytes, type={ct}"


test("[E10] Export nuocmia after empty", t10)

# ── Print results ─────────────────────────────────────

print("\n" + "=" * 70)
print("EDGE CASE TEST RESULTS")
print("=" * 70)
for r in results:
    print(r)

print("\n" + "=" * 70)
if errors:
    print(f"FAILURES: {len(errors)}")
    for e in errors:
        print(f"  {e}")
else:
    print("ALL EDGE CASE TESTS PASSED!")
print("=" * 70)
