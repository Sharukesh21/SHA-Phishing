import os

file_path = 'frontend_legacy/reports/index.html'
with open(file_path, 'r', encoding='utf-8') as f:
    content = f.read()

# Fix #7: Change "Generate PDF" to "Export Report (CSV)" accurately representing functionality
old_btn = '''                            btn.innerHTML = '<i class="fa-solid fa-file-pdf mr-2"></i> Generate PDF Report';
                            btn.onclick = function () {
                                // Download the CSV as a fallback — full PDF requires backend integration'''
                                
new_btn = '''                            btn.innerHTML = '<i class="fa-solid fa-file-csv mr-2"></i> Export Data to CSV';
                            btn.onclick = function () {
                                // Accurate reflection: exports to CSV instead of pretending to be PDF'''
                                
if 'Generate PDF Report' in content:
    content = content.replace(old_btn, new_btn)
    with open(file_path, 'w', encoding='utf-8') as f:
        f.write(content)
    print("Reports page button renamed to accurately reflect CSV export.")
