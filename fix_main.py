import sys

def run():
    with open('main.py', 'r', encoding='utf-8') as f:
        lines = f.readlines()
        
    start_idx = -1
    for i, line in enumerate(lines):
        if line.startswith('from typing import List'):
            start_idx = i
            break
            
    end_idx = -1
    for i, line in enumerate(lines):
        if line.startswith('# ─── Trang chủ ──────────────────────────────────────────'):
            end_idx = i
            break
            
    pre = lines[:start_idx]
    post = lines[end_idx:]
    
    new_code = """from typing import List

async def process_image(image_bytes, mime_type, engine, excel_type, api_key, ollama_model, tesseract_path):
    import json, re, cv2, pytesseract, numpy as np
    from io import BytesIO
    text = ''
    data = []
    
    if excel_type == "giuxe":
        prompt = '''Trích xuất thông tin chấm công/thu chi từ hình ảnh này (dành cho giữ xe).
        Trả về kết quả dưới dạng một danh sách JSON, mỗi phần tử là một object có 3 thuộc tính:
        - "Ngày tháng": (định dạng DD/MM/YYYY, bắt buộc đầy đủ 4 số năm ví dụ "19/05/2026" chứ không được viết thiếu như "19/05/202". Nếu cả bảng tính/ảnh chỉ có một ngày tháng chung duy nhất, hãy điền ngày tháng đó cho TẤT CẢ các dòng trích xuất từ ảnh đó, không được để trống "").
        - "Làm/Nghỉ": (ghi "Làm" hoặc "Nghỉ", nếu có ký hiệu làm thì là Làm)
        - "Số tiền": (số nguyên, bỏ các dấu phẩy hoặc chấm, ví dụ 100000)
        Chỉ trả về MỘT danh sách JSON thuần túy (valid JSON array), tuyệt đối KHÔNG có markdown, KHÔNG có văn bản nào khác.
        Ví dụ: [{"Ngày tháng": "01/01/2026", "Làm/Nghỉ": "Làm", "Số tiền": 50000}]'''
        expected_cols = ["Ngày tháng", "Làm/Nghỉ", "Số tiền"]
    else:
        prompt = '''Trích xuất thông tin từ hình ảnh hóa đơn/biên lai/bảng tính này.
        Trả về kết quả dưới dạng một danh sách JSON, mỗi phần tử là một object có 3 thuộc tính:
        - "Ngày tháng": (định dạng DD/MM/YYYY, bắt buộc đầy đủ 4 số năm ví dụ "19/05/2026" chứ không được viết thiếu như "19/05/202". Nếu cả hóa đơn/bảng tính/ảnh chỉ có một ngày tháng chung duy nhất ghi ở đầu/góc hoặc bất kỳ đâu, hãy tự động điền ngày tháng đó cho TẤT CẢ các khoản mục trích xuất được từ ảnh đó, không được để trống "").
        - "Loại": (tên loại hàng hóa, dịch vụ, hoặc loại thu chi)
        - "Số tiền": (số nguyên, bỏ các dấu phẩy hoặc chấm, ví dụ 100000)
        Chỉ trả về MỘT danh sách JSON thuần túy (valid JSON array), tuyệt đối KHÔNG có markdown, KHÔNG có văn bản nào khác.
        Ví dụ: [{"Ngày tháng": "01/01/2026", "Loại": "Nước uống", "Số tiền": 50000}]'''
        expected_cols = ["Ngày tháng", "Loại", "Số tiền"]

    if engine == "gemini":
        if not api_key:
            api_key = os.environ.get("GEMINI_API_KEY", "")
            
        if not api_key:
            return [{"error": "Vui lòng nhập API Key Gemini hoặc thiết lập biến môi trường GEMINI_API_KEY."}], ""

        # Load image using Pillow
        try:
            from PIL import Image
            import io
            img = Image.open(io.BytesIO(image_bytes))
            img.load()
        except Exception as e:
            return [{"error": f"Lỗi đọc ảnh: {str(e)}"}], ""

        text = ""
        try:
            from google import genai
            client = genai.Client(api_key=api_key)
            response = client.models.generate_content(
                model='gemini-2.5-flash-lite',
                contents=[img, prompt]
            )
            text = response.text.strip()
        except Exception as e:
            return [{"error": f"Lỗi Model Gemini 2.5 Flash-Lite: {str(e)}"}], ""
            
        # Robustly find the first '[' and last ']' to extract JSON array
        json_str = text
        start_idx = text.find('[')
        end_idx = text.rfind(']')
        if start_idx != -1 and end_idx != -1 and start_idx < end_idx:
            json_str = text[start_idx:end_idx+1]
            
        try:
            data = json.loads(json_str)
        except Exception as e:
            data = [{"error": f"Lỗi phân tích JSON từ Gemini 2.5 Flash-Lite. Kết quả trả về: {text[:100]}..."}]

            
    elif engine == "ollama":
        import urllib.request
        import base64
        
        if not ollama_model:
            return [{"error": "Vui lòng nhập tên Model Ollama."}], ""
            
        base64_image = base64.b64encode(image_bytes).decode('utf-8')
        
        prompt_ollama = '''Trích xuất toàn bộ dữ liệu văn bản, ngày tháng và số tiền có trong bức ảnh này. KHÔNG ĐƯỢC MIÊU TẢ BỨC ẢNH. CHỈ ĐỌC CHỮ TRONG ẢNH.
        Trả về dưới dạng JSON array: [{"Ngày tháng": "15/05/2026", "Loại": "Nước uống", "Số tiền": 50000}]
        Nếu không thể xuất JSON, hãy gõ lại chính xác từng dòng chữ có trong ảnh.'''
        req_data = {
            "model": ollama_model,
            "prompt": prompt_ollama,
            "images": [base64_image],
            "stream": False
        }
        
        try:
            req = urllib.request.Request(
                "http://localhost:11434/api/generate",
                data=json.dumps(req_data).encode('utf-8'),
                headers={"Content-Type": "application/json"}
            )
            response = urllib.request.urlopen(req, timeout=120)
            result = json.loads(response.read().decode('utf-8'))
            text = result.get("response", "").strip()
            
            if text.startswith("```json"): text = text[7:]
            if text.startswith("```"): text = text[3:]
            if text.endswith("```"): text = text[:-3]
            text = text.strip()
            
            try:
                data = json.loads(text)
            except json.JSONDecodeError:
                lines = text.split('\\n')
                data = []
                date_pattern = re.compile(r'(\d{1,2}[/-]\d{1,2}[/-]\d{2,4})')
                money_pattern = re.compile(r'(\d+(?:[.,]\d+)*)')
                
                for line in lines:
                    line = line.strip()
                    if not line: continue
                        
                    dates = date_pattern.findall(line)
                    date_str = dates[0] if dates else ""
                    
                    line_no_date = line
                    if date_str:
                        line_no_date = line_no_date.replace(date_str, "")
                        
                    amounts_str = money_pattern.findall(line_no_date)
                    amount = 0
                    amount_str = ""
                    if amounts_str:
                        amount_str = amounts_str[-1]
                        last_amt_str = amount_str.replace('.', '').replace(',', '')
                        if last_amt_str.isdigit():
                            amount = int(last_amt_str)
                    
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
                        
                        clean_line = re.sub(r'(?i)\\b(vnd|đ|d|đồng)\\b', '', clean_line)
                        loai = clean_line.strip()
                        loai = re.sub(r'^[\W_]+|[\W_]+$', '', loai).strip()
                        
                        if date_str or amount > 0 or len(loai) > 2:
                            data.append({
                                "Ngày tháng": date_str,
                                "Loại": loai if loai else "Không rõ",
                                "Số tiền": amount
                            })
                
                data = [r for r in data if r.get("Số tiền", 0) > 0 or r.get("Ngày tháng", "")]
        except urllib.error.URLError:
            return [{"error": "Không thể kết nối đến Ollama. Đảm bảo Ollama đang chạy ở port 11434."}], ""
            
    else:
        if tesseract_path:
            import os
            tesseract_path = tesseract_path.strip('\"\\' ')
            if not tesseract_path.lower().endswith("tesseract.exe"):
                tesseract_path = os.path.join(tesseract_path, "tesseract.exe")
            pytesseract.pytesseract.tesseract_cmd = tesseract_path
        elif TESSERACT_AUTO_PATH:
            pytesseract.pytesseract.tesseract_cmd = TESSERACT_AUTO_PATH
            
        nparr = np.frombuffer(image_bytes, np.uint8)
        img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        
        if img is None:
            return [{"error": "Không thể đọc hình ảnh."}], ""
            
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        
        try:
            text = pytesseract.image_to_string(gray, lang='vie+eng')
        except pytesseract.TesseractNotFoundError:
            return [{"error": "Không tìm thấy Tesseract OCR. Vui lòng cài đặt và cung cấp đúng đường dẫn Tesseract."}], ""
            
        lines = text.split('\\n')
        data = []
        
        date_pattern = re.compile(r'(\d{1,2}[/-]\d{1,2}[/-]\d{2,4})')
        money_pattern = re.compile(r'(\d+(?:[.,]\d+)*)')
        
        for line in lines:
            line = line.strip()
            if not line:
                continue
                
            dates = date_pattern.findall(line)
            date_str = dates[0] if dates else ""
            
            line_no_date = line
            if date_str:
                line_no_date = line_no_date.replace(date_str, "")
                
            amounts_str = money_pattern.findall(line_no_date)
            amount = 0
            amount_str = ""
            if amounts_str:
                amount_str = amounts_str[-1]
                last_amt_str = amount_str.replace('.', '').replace(',', '')
                if last_amt_str.isdigit():
                    amount = int(last_amt_str)
            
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
                
                clean_line = re.sub(r'(?i)\\b(vnd|đ|d|đồng)\\b', '', clean_line)
                loai = clean_line.strip()
                loai = re.sub(r'^[\W_]+|[\W_]+$', '', loai).strip()
                
                if date_str or amount > 0 or len(loai) > 2:
                    data.append({
                        "Ngày tháng": date_str,
                        "Loại": loai if loai else "Không rõ",
                        "Số tiền": amount
                    })
                    
        data = [r for r in data if r.get("Số tiền", 0) > 0 or r.get("Ngày tháng", "")]

    if not data:
        raw_preview = text.replace('\\n', ' ')[:200]
        if excel_type == "giuxe":
            data.append({"Ngày tháng": "Lỗi", "Làm/Nghỉ": f"AI/OCR đọc được: {raw_preview}", "Số tiền": 0})
        else:
            data.append({"Ngày tháng": "Lỗi", "Loại": f"AI/OCR đọc được: {raw_preview}", "Số tiền": 0})
            
    return data, text

@app.post("/api/excel-nhanh")
async def excel_nhanh(
    files: List[UploadFile] = File(...), 
    tesseract_path: str = Form(""), 
    api_key: str = Form(""), 
    ollama_model: str = Form(""),
    excel_type: str = Form("chung"), 
    engine: str = Form("tesseract")
):
    try:
        all_data = []
        for file in files:
            image_bytes = await file.read()
            data, text = await process_image(image_bytes, file.content_type, engine, excel_type, api_key, ollama_model, tesseract_path)
            if data and "error" in data[0]:
                return JSONResponse(status_code=400, content={"error": data[0]["error"]})
            all_data.extend(data)
            
        output = BytesIO()
        df = pd.DataFrame(all_data)
        
        expected_cols = ["Ngày tháng", "Làm/Nghỉ", "Số tiền"] if excel_type == "giuxe" else ["Ngày tháng", "Loại", "Số tiền"]
        for c in expected_cols:
            if c not in df.columns:
                df[c] = ""
        df = df[expected_cols]
        
        with pd.ExcelWriter(output, engine="openpyxl") as writer:
            df.to_excel(writer, index=False, sheet_name="Data")
        output.seek(0)
        
        return StreamingResponse(
            output,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": "attachment; filename=excel-nhanh.xlsx"}
        )
        
    except Exception as e:
        return JSONResponse(status_code=400, content={"error": f"Lỗi: {str(e)}"})

"""
    
    with open('main.py', 'w', encoding='utf-8') as f:
        f.writelines(pre)
        f.write(new_code)
        f.writelines(post)

run()
