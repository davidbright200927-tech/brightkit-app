import sqlite3
from pathlib import Path
from werkzeug.security import generate_password_hash

base=Path(__file__).resolve().parent
conn=sqlite3.connect(base/'brightkit.db')
conn.execute('''CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY AUTOINCREMENT,name TEXT NOT NULL,email TEXT UNIQUE NOT NULL,password_hash TEXT NOT NULL,country TEXT,age INTEGER,role TEXT DEFAULT 'user',balance_cents INTEGER DEFAULT 1000,active INTEGER DEFAULT 1,created_at TEXT DEFAULT CURRENT_TIMESTAMP)''')
conn.execute('INSERT OR IGNORE INTO users(name,email,password_hash,country,age,role,balance_cents) VALUES(?,?,?,?,?,?,?)',('BrightHope Admin','admin@brighthope.local',generate_password_hash('Admin123!'),'United States',30,'admin',1000))
conn.commit(); conn.close()
print('Admin created: admin@brighthope.local')
