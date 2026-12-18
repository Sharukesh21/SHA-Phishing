import sqlite3
conn = sqlite3.connect('backend_legacy/instance/phishing.db')
c = conn.cursor()
c.execute("SELECT id, status, name FROM simulation_campaign")
for row in c.fetchall():
    print(row)
