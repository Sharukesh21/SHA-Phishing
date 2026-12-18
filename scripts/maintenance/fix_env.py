import os
import re

file_path = 'backend_legacy/.env'
with open(file_path, 'r', encoding='utf-8') as f:
    content = f.read()

# Fix the broken line
broken_line = 'SMTP_PASSWORD=SG.38aLiVcHTsakgIbhQ7zZMg.br_o8slwdqEmz5y6AXzTkHu6Lnahhw_TLi48L4q5EW4SECRET_KEY=1ef62c7ea9425725bac269c124f9a97bc6362a2020b31e1b8a8f0bbc06fc33e9'
fixed_lines = 'SMTP_PASSWORD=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\nSECRET_KEY=1ef62c7ea9425725bac269c124f9a97bc6362a2020b31e1b8a8f0bbc06fc33e9'

if broken_line in content:
    content = content.replace(broken_line, fixed_lines)
    with open(file_path, 'w', encoding='utf-8') as f:
        f.write(content)
    print("Fixed the missing newline issue in .env")
else:
    print("Broken line not found.")
