import re

with open('main.py', 'r', encoding='utf-8') as f:
    content = f.read()

# 1. Update process_image signature
content = re.sub(
    r'async def process_image\(image_bytes, mime_type, engine, excel_type, api_key, ollama_model, tesseract_path\):',
    r'async def process_image(image_bytes, mime_type, excel_type, api_key):',
    content
)

# 2. Update excel_nhanh signature
content = re.sub(
    r'    files: List\[UploadFile\] = File\(\.\.\.\), \n    tesseract_path: str = Form\(\"\"\), \n    api_key: str = Form\(\"\"\), \n    ollama_model: str = Form\(\"\"\),\n    excel_type: str = Form\(\"chung\"\), \n    engine: str = Form\(\"tesseract\"\)',
    r'    files: List[UploadFile] = File(...), \n    api_key: str = Form(""), \n    excel_type: str = Form("chung")',
    content
)

# 3. Update call to process_image in excel_nhanh
content = re.sub(
    r'data, text = await process_image\(image_bytes, file\.content_type, engine, excel_type, api_key, ollama_model, tesseract_path\)',
    r'data, text = await process_image(image_bytes, file.content_type, excel_type, api_key)',
    content
)

# 4. Remove `if engine == "gemini":` level indenting (Optional, but let's just remove the if and the whole ollama and tesseract block).
# It's safer to do this with string manipulation.

start_str = '    if engine == "gemini":'
end_str = '    if not data:'

start_idx = content.find(start_str)
end_idx = content.find(end_str)

if start_idx != -1 and end_idx != -1:
    gemini_block = content[start_idx:end_idx]
    
    # We want to extract only the contents of `if engine == "gemini":` and remove the `elif` and `else` blocks.
    # The gemini block ends before `elif engine == "ollama":`
    ollama_start = gemini_block.find('    elif engine == "ollama":')
    if ollama_start != -1:
        gemini_only = gemini_block[:ollama_start]
        # unindent gemini_only
        lines = gemini_only.split('\n')
        # Skip the first line `if engine == "gemini":`
        new_lines = []
        for line in lines[1:]:
            if line.startswith('        '):
                new_lines.append(line[4:])
            elif line.startswith('    '):
                new_lines.append(line[4:])
            else:
                new_lines.append(line)
        new_gemini_block = '\n'.join(new_lines)
        
        content = content[:start_idx] + new_gemini_block + content[end_idx:]

with open('main.py', 'w', encoding='utf-8') as f:
    f.write(content)
print("done")
