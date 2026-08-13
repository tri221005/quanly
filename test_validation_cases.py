"""Validation tests — written FIRST (TDD RED phase), expecting to FAIL then fix."""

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


# ── These tests should FAIL initially (RED) — we'll fix the code after ──


def t1():
    """POST nuocmia with negative price should be rejected"""
    r = requests.post(
        f"{base}/api/nuocmia", json={"type": "ly", "price": -5000, "qty": 1}
    )
    assert r.status_code == 422, f"status={r.status_code} body={r.text}"
    return f"status={r.status_code} (expected 422)"


test("[V1] Reject negative price", t1)


def t2():
    """POST nuocmia with zero qty should be rejected"""
    r = requests.post(
        f"{base}/api/nuocmia", json={"type": "ly", "price": 10000, "qty": 0}
    )
    assert r.status_code == 422, f"status={r.status_code} body={r.text}"
    return f"status={r.status_code} (expected 422)"


test("[V2] Reject zero qty", t2)


def t3():
    """POST nuocmia with negative qty should be rejected"""
    r = requests.post(
        f"{base}/api/nuocmia", json={"type": "ly", "price": 10000, "qty": -1}
    )
    assert r.status_code == 422, f"status={r.status_code} body={r.text}"
    return f"status={r.status_code} (expected 422)"


test("[V3] Reject negative qty", t3)


def t4():
    """POST nhaphang with negative so_luong should be rejected"""
    r = requests.post(
        f"{base}/api/nhaphang",
        json={"nguyen_lieu_id": 1, "so_luong": -10, "gia_nhap": 100000},
    )
    assert r.status_code == 422, f"status={r.status_code} body={r.text}"
    return f"status={r.status_code} (expected 422)"


test("[V4] Reject negative import qty", t4)


def t5():
    """POST giuxe/in with empty bien_so should be rejected"""
    r = requests.post(f"{base}/api/giuxe/in", json={"bien_so": "", "loai_ve": "ngay"})
    assert r.status_code == 422, f"status={r.status_code} body={r.text}"
    return f"status={r.status_code} (expected 422)"


test("[V5] Reject empty bien_so", t5)


print("\n" + "=" * 70)
print("VALIDATION TEST RESULTS")
print("=" * 70)
for r in results:
    print(r)

print("\n" + "=" * 70)
if errors:
    print(f"FAILURES: {len(errors)}")
    for e in errors:
        print(f"  {e}")
else:
    print("ALL VALIDATION TESTS PASSED!")
print("=" * 70)
