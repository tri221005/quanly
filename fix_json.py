import re
with open('main.py', 'r', encoding='utf-8') as f:
    content = f.read()

content = re.sub(r'return JSONResponse\(status_code=400, content={\"error\": (.*?)}\)', r'return [{"error": \1}], ""', content)

with open('main.py', 'w', encoding='utf-8') as f:
    f.write(content)
