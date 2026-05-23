import sys

with open('main.py', 'r', encoding='utf-8') as f:
    lines = f.readlines()

out_lines = []
for i, line in enumerate(lines):
    if line.startswith('@app.post("/api/excel-nhanh")'):
        idx = i
        break

pre_lines = lines[:idx]
rest_lines = lines[idx:]

# Find where processing ends and saving starts
end_idx = -1
for i, line in enumerate(rest_lines):
    if 'if not data:' in line:
        end_idx = i
        break

func_sig_and_try = rest_lines[:13]
processing_lines = rest_lines[13:end_idx]
saving_lines = rest_lines[end_idx:]

new_func = []
new_func.append("from typing import List\n")
new_func.append("async def process_image(image_bytes, engine, excel_type, api_key, ollama_model, tesseract_path):\n")
new_func.append("    text = ''\n")
new_func.append("    data = []\n")

for line in processing_lines:
    if line.startswith('        '):
        new_func.append('    ' + line[8:])
    elif line.startswith(' '):
        new_func.append(line[4:])
    else:
        new_func.append(line)

new_func.append("    return data, text\n\n")

sig_lines = []
for line in func_sig_and_try:
    if 'file: UploadFile = File(...),' in line:
        sig_lines.append('    files: List[UploadFile] = File(...), \n')
    elif 'image_bytes = await file.read()' in line:
        sig_lines.append('        all_data = []\n')
        sig_lines.append('        all_text = ""\n')
        sig_lines.append('        for file in files:\n')
        sig_lines.append('            image_bytes = await file.read()\n')
        sig_lines.append('            data, text = await process_image(image_bytes, engine, excel_type, api_key, ollama_model, tesseract_path)\n')
        sig_lines.append('            all_data.extend(data)\n')
        sig_lines.append('            all_text += text + " "\n')
        sig_lines.append('        data = all_data\n')
        sig_lines.append('        text = all_text\n')
    else:
        sig_lines.append(line)

with open('main.py', 'w', encoding='utf-8') as f:
    f.writelines(pre_lines + new_func + sig_lines + saving_lines)

print("Refactoring done")
