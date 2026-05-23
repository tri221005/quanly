import re

def test_parsing(text, excel_type="chung"):
    lines = text.split('\n')
    data = []
    
    date_pattern = re.compile(r'(\d{1,2}[/-]\d{1,2}[/-]\d{2,4})')
    money_pattern = re.compile(r'(?:\D|^)(\d{1,3}(?:[.,]\d{3})+|\d{4,})(?:\D|$)')
    
    for line in lines:
        line = line.strip()
        if not line:
            continue
            
        dates = date_pattern.findall(line)
        date_str = dates[0] if dates else ""
        
        amounts = money_pattern.findall(line)
        amount_str = amounts[-1] if amounts else ""
        amount = int(re.sub(r'[.,]', '', amount_str)) if amount_str else 0
        
        if excel_type == "giuxe":
            lam_nghi = "Làm"
            lower_line = line.lower()
            if "nghỉ" in lower_line or "nghi" in lower_line or "off" in lower_line:
                lam_nghi = "Nghỉ"
            if date_str or amount > 0 or "làm" in lower_line or "nghỉ" in lower_line:
                data.append({
                    "Ngày tháng": date_str,
                    "Làm/Nghỉ": lam_nghi,
                    "Số tiền": amount
                })
        else:
            clean_line = line
            if date_str:
                clean_line = clean_line.replace(date_str, "")
            if amount_str:
                clean_line = clean_line.replace(amount_str, "")
            
            clean_line = re.sub(r'(?i)\b(vnd|đ|d|đồng)\b', '', clean_line)
            loai = clean_line.strip()
            loai = re.sub(r'^[\W_]+|[\W_]+$', '', loai).strip()
            
            if date_str or amount > 0 or len(loai) > 2:
                data.append({
                    "Ngày tháng": date_str,
                    "Loại": loai if loai else "Không rõ",
                    "Số tiền": amount
                })
                
    data = [r for r in data if r.get("Số tiền", 0) > 0 or r.get("Ngày tháng", "")]
    return data

# MOCK DATA
text_chung = """
Hóa đơn thanh toán
15/05/2026 Nước uống 50,000 Đ
16/05/2026 Bánh mì 25.000
Tiền điện 1500000 VND
"""

text_giuxe = """
Bảng chấm công giữ xe
15/05/2026 Làm 100,000
16-05-2026 Nghỉ 0
17/05/2026 Làm 100000
"""

print("--- Test CHUNG ---")
for row in test_parsing(text_chung, "chung"):
    print(row)

print("\n--- Test GIU XE ---")
for row in test_parsing(text_giuxe, "giuxe"):
    print(row)
