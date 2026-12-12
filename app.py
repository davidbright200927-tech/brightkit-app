import os, sqlite3, secrets
from datetime import datetime, timedelta
from functools import wraps
from flask import Flask, request, jsonify, send_from_directory, session
from flask_cors import CORS
from werkzeug.security import generate_password_hash, check_password_hash
import requests
from dotenv import load_dotenv

BASE_DIR=os.path.dirname(os.path.abspath(__file__))
DB_DIR=os.environ.get('DB_DIR',BASE_DIR)
os.makedirs(DB_DIR,exist_ok=True)
DB_PATH=os.path.join(DB_DIR,'brightkit.db')
app=Flask(__name__,static_folder='.',static_url_path='')
load_dotenv(os.path.join(os.path.dirname(os.path.abspath(__file__)),'.env'))
app.secret_key=os.environ.get('BRIGHTKIT_SECRET',secrets.token_hex(32))
app.config.update(SESSION_COOKIE_HTTPONLY=True,SESSION_COOKIE_SAMESITE='Lax',PERMANENT_SESSION_LIFETIME=timedelta(days=7),SESSION_COOKIE_SECURE=os.environ.get('RENDER','')!='')
CORS(app,supports_credentials=True)

def db():
    conn=sqlite3.connect(DB_PATH)
    conn.row_factory=sqlite3.Row
    return conn

def init_db():
    conn=db()
    conn.executescript('''
    CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY AUTOINCREMENT,name TEXT NOT NULL,email TEXT UNIQUE NOT NULL,password_hash TEXT NOT NULL,country TEXT,age INTEGER,role TEXT DEFAULT 'user',balance_cents INTEGER DEFAULT 1000,active INTEGER DEFAULT 1,created_at TEXT DEFAULT CURRENT_TIMESTAMP);
    CREATE TABLE IF NOT EXISTS tasks(id INTEGER PRIMARY KEY AUTOINCREMENT,user_id INTEGER,name TEXT NOT NULL,reward_cents INTEGER NOT NULL,status TEXT DEFAULT 'available',proof TEXT,link TEXT,created_at TEXT,updated_at TEXT,FOREIGN KEY(user_id) REFERENCES users(id));
    CREATE TABLE IF NOT EXISTS payouts(id INTEGER PRIMARY KEY AUTOINCREMENT,user_id INTEGER,amount_cents INTEGER NOT NULL,status TEXT DEFAULT 'completed',bank_name TEXT,last4 TEXT,created_at TEXT DEFAULT CURRENT_TIMESTAMP,FOREIGN KEY(user_id) REFERENCES users(id));
    CREATE TABLE IF NOT EXISTS audit_log(id INTEGER PRIMARY KEY AUTOINCREMENT,user_id INTEGER,action TEXT,details TEXT,created_at TEXT DEFAULT CURRENT_TIMESTAMP);
    CREATE TABLE IF NOT EXISTS account_tokens(id INTEGER PRIMARY KEY AUTOINCREMENT,user_id INTEGER NOT NULL,token TEXT UNIQUE NOT NULL,kind TEXT NOT NULL,expires_at TEXT NOT NULL,used INTEGER DEFAULT 0,created_at TEXT DEFAULT CURRENT_TIMESTAMP,FOREIGN KEY(user_id) REFERENCES users(id));
    ''')
    for statement in (
        "ALTER TABLE users ADD COLUMN email_verified INTEGER DEFAULT 0",
        "ALTER TABLE users ADD COLUMN paypal_email TEXT",
    ):
        try:
            conn.execute(statement)
        except sqlite3.OperationalError:
            pass
    conn.commit(); conn.close()

init_db()

def login_required(fn):
    @wraps(fn)
    def wrapped(*args,**kwargs):
        if 'user_id' not in session:return jsonify(error='Login required'),401
        return fn(*args,**kwargs)
    return wrapped

def admin_required(fn):
    @wraps(fn)
    @login_required
    def wrapped(*args,**kwargs):
        conn=db(); user=conn.execute('SELECT role FROM users WHERE id=?',(session['user_id'],)).fetchone(); conn.close()
        if not user or user['role']!='admin':return jsonify(error='Admin access required'),403
        return fn(*args,**kwargs)
    return wrapped

def task_catalog():
    return [('Complete a 10-minute survey',400),('Take 5 photos of a local product',1200),('Write a short product review',800),('Help test a new website',2000)]

@app.route('/')
def index():return send_from_directory(BASE_DIR,'index.html')

@app.route('/<path:path>')
def assets(path):
    return send_from_directory(BASE_DIR,path)

@app.route('/api/signup',methods=['POST'])
def signup():
    data=request.get_json(silent=True) or request.form
    name=(data.get('name') or '').strip(); email=(data.get('email') or '').strip().lower(); password=data.get('password') or ''
    if len(name)<2 or '@' not in email or len(password)<8:return jsonify(error='Use a valid name, email, and password of at least 8 characters'),400
    conn=db()
    try:
        cur=conn.execute('INSERT INTO users(name,email,password_hash,country,age) VALUES(?,?,?,?,?)',(name,email,generate_password_hash(password),(data.get('country') or ''),int(data.get('age') or 0)))
        user_id=cur.lastrowid
        now=datetime.utcnow().isoformat()
        for name,reward in task_catalog():conn.execute('INSERT INTO tasks(user_id,name,reward_cents,status,created_at,updated_at) VALUES(?,?,?,?,?,?)',(user_id,name,reward,'available',now,now))
        conn.commit()
    except sqlite3.IntegrityError:conn.close();return jsonify(error='Email already registered'),409
    conn.close();session.clear();session['user_id']=user_id;session.permanent=True
    return jsonify(ok=True,user={'id':user_id,'name':name,'email':email,'country':data.get('country') or ''})

@app.route('/api/login',methods=['POST'])
def login():
    data=request.get_json(silent=True) or request.form
    conn=db(); user=conn.execute('SELECT * FROM users WHERE email=?',(data.get('email','').strip().lower(),)).fetchone()
    if not user or not check_password_hash(user['password_hash'],data.get('password','')) or not user['active']:
        conn.close();return jsonify(error='Invalid login'),401
    conn.close();session.clear();session['user_id']=user['id'];session.permanent=True
    return jsonify(ok=True,user={'id':user['id'],'name':user['name'],'email':user['email'],'country':user['country']})

@app.route('/api/logout',methods=['POST'])
def logout():session.clear();return jsonify(ok=True)

@app.route('/api/me')
@login_required
def me():
    conn=db(); u=conn.execute('SELECT id,name,email,country,age,balance_cents,role FROM users WHERE id=?',(session['user_id'],)).fetchone(); tasks=conn.execute('SELECT id,name,reward_cents,status,proof,link,updated_at FROM tasks WHERE user_id=? ORDER BY id',(session['user_id'],)).fetchall(); payouts=conn.execute('SELECT id,amount_cents,status,bank_name,last4,created_at FROM payouts WHERE user_id=? ORDER BY id DESC',(session['user_id'],)).fetchall(); conn.close()
    return jsonify(user=dict(u),tasks=[dict(t) for t in tasks],payouts=[dict(p) for p in payouts])

@app.route('/api/tasks/<int:task_id>/start',methods=['POST'])
@login_required
def start_task(task_id):
    conn=db(); task=conn.execute('SELECT * FROM tasks WHERE id=? AND user_id=?',(task_id,session['user_id'])).fetchone()
    if not task:return jsonify(error='Task not found'),404
    if task['status']!='available':conn.close();return jsonify(error='Task cannot be started'),400
    conn.execute('UPDATE tasks SET status=?,updated_at=? WHERE id=?',('working',datetime.utcnow().isoformat(),task_id));conn.commit();conn.close()
    return jsonify(ok=True,status='working')

@app.route('/api/tasks/<int:task_id>/submit',methods=['POST'])
@login_required
def submit_task(task_id):
    data=request.get_json(silent=True) or request.form
    proof=(data.get('proof') or '').strip(); link=(data.get('link') or '').strip()
    if len(proof)<10:return jsonify(error='Provide a clear work summary'),400
    conn=db(); task=conn.execute('SELECT * FROM tasks WHERE id=? AND user_id=?',(task_id,session['user_id'])).fetchone()
    if not task:return jsonify(error='Task not found'),404
    if task['status'] not in ('available','working'):conn.close();return jsonify(error='Task already submitted or approved'),400
    conn.execute('UPDATE tasks SET status=?,proof=?,link=?,updated_at=? WHERE id=?',('submitted',proof,link,datetime.utcnow().isoformat(),task_id));conn.commit();conn.close()
    return jsonify(ok=True,status='submitted')

@app.route('/api/payouts',methods=['POST'])
@login_required
def payout():
    data=request.get_json(silent=True) or request.form
    amount=int(float(data.get('amount',0))*100)
    paypal=(data.get('paypalEmail') or '').strip().lower()
    if '@' not in paypal:return jsonify(error='A valid PayPal email is required'),400
    conn=db(); u=conn.execute('SELECT balance_cents FROM users WHERE id=?',(session['user_id'],)).fetchone()
    if amount<1000:return jsonify(error='Minimum payout is $10'),400
    if not u or amount>u['balance_cents']:return jsonify(error='Insufficient balance'),400
    result=process_paypal_payout(paypal,amount)
    if result['status']=='failed':
        conn.close()
        return jsonify(error='PayPal payout could not be submitted. Check PayPal credentials and try again.'),502
    conn.execute('UPDATE users SET balance_cents=balance_cents-?,paypal_email=? WHERE id=?',(amount,paypal,session['user_id']))
    conn.execute('INSERT INTO payouts(user_id,amount_cents,status,bank_name,last4,created_at) VALUES(?,?,?,?,?,?)',(session['user_id'],amount,result['status'],'PayPal',paypal[-4:],datetime.utcnow().isoformat()))
    conn.execute('INSERT INTO audit_log(user_id,action,details) VALUES(?,?,?)',(session['user_id'],'paypal_payout',f"{result['provider']} ${amount/100:.2f} {result['provider_ref']}"))
    conn.commit();conn.close()
    return jsonify(ok=True,status=result['status'],provider=result['provider'],amount_cents=amount)

@app.route('/api/admin/users')
@admin_required
def admin_users():
    conn=db(); users=conn.execute('SELECT id,name,email,country,balance_cents,role,active,created_at FROM users ORDER BY id DESC').fetchall(); conn.close()
    return jsonify(users=[dict(u) for u in users])

@app.route('/api/admin/tasks')
@admin_required
def admin_tasks():
    conn=db(); tasks=conn.execute('SELECT t.id,t.user_id,u.name AS user_name,t.name,t.reward_cents,t.status,t.proof,t.link,t.updated_at FROM tasks t JOIN users u ON u.id=t.user_id ORDER BY t.updated_at DESC').fetchall(); conn.close()
    return jsonify(tasks=[dict(t) for t in tasks])

@app.route('/api/admin/tasks/<int:task_id>/approve',methods=['POST'])
@admin_required
def approve_task(task_id):
    conn=db(); task=conn.execute('SELECT * FROM tasks WHERE id=?',(task_id,)).fetchone()
    if not task or task['status']!='submitted':conn.close();return jsonify(error='Submitted task not found'),404
    conn.execute('UPDATE tasks SET status=?,updated_at=? WHERE id=?',('approved',datetime.utcnow().isoformat(),task_id));conn.execute('UPDATE users SET balance_cents=balance_cents+? WHERE id=?',(task['reward_cents'],task['user_id']));conn.execute('INSERT INTO audit_log(user_id,action,details) VALUES(?,?,?)',(task['user_id'],'task_approved',task['name']));conn.commit();conn.close()
    return jsonify(ok=True,status='approved')

@app.route('/api/admin/tasks/<int:task_id>/reject',methods=['POST'])
@admin_required
def reject_task(task_id):
    conn=db(); conn.execute('UPDATE tasks SET status=?,proof=?,updated_at=? WHERE id=?',('available','',datetime.utcnow().isoformat(),task_id));conn.commit();conn.close();return jsonify(ok=True,status='available')

@app.route('/api/verify/request',methods=['POST'])
@login_required
def verify_request():
    conn=db(); user=conn.execute('SELECT id,email FROM users WHERE id=?',(session['user_id'],)).fetchone()
    token=secrets.token_urlsafe(32); expires=(datetime.utcnow()+timedelta(hours=24)).isoformat()
    conn.execute('INSERT INTO account_tokens(user_id,token,kind,expires_at) VALUES(?,?,?,?)',(user['id'],token,'verify',expires));conn.commit();conn.close()
    return jsonify(ok=True,demo_token=token)

@app.route('/api/verify/<token>',methods=['POST'])
def verify_email(token):
    conn=db(); row=conn.execute("SELECT * FROM account_tokens WHERE token=? AND kind='verify' AND used=0 AND expires_at>?",(token,datetime.utcnow().isoformat())).fetchone()
    if not row:conn.close();return jsonify(error='Invalid or expired verification link'),400
    conn.execute('UPDATE users SET email_verified=1 WHERE id=?',(row['user_id'],));conn.execute('UPDATE account_tokens SET used=1 WHERE id=?',(row['id'],));conn.commit();conn.close();return jsonify(ok=True,email_verified=True)

@app.route('/api/password/reset/request',methods=['POST'])
def reset_request():
    data=request.get_json(silent=True) or request.form; conn=db(); user=conn.execute('SELECT id FROM users WHERE email=?',(data.get('email','').strip().lower(),)).fetchone()
    if user:
        token=secrets.token_urlsafe(32);expires=(datetime.utcnow()+timedelta(hours=1)).isoformat();conn.execute('INSERT INTO account_tokens(user_id,token,kind,expires_at) VALUES(?,?,?,?)',(user['id'],token,'reset',expires))
    conn.commit();conn.close();return jsonify(ok=True,demo_token=token if user else None)

@app.route('/api/password/reset/<token>',methods=['POST'])
def reset_password(token):
    data=request.get_json(silent=True) or request.form; password=data.get('password') or ''
    if len(password)<8:return jsonify(error='Password must be at least 8 characters'),400
    conn=db();row=conn.execute("SELECT * FROM account_tokens WHERE token=? AND kind='reset' AND used=0 AND expires_at>?",(token,datetime.utcnow().isoformat())).fetchone()
    if not row:conn.close();return jsonify(error='Invalid or expired reset link'),400
    conn.execute('UPDATE users SET password_hash=? WHERE id=?',(generate_password_hash(password),row['user_id']));conn.execute('UPDATE account_tokens SET used=1 WHERE id=?',(row['id'],));conn.commit();conn.close();return jsonify(ok=True,password_reset=True)

@app.route('/admin')
def admin_page():return send_from_directory(BASE_DIR,'admin.html')

def process_paypal_payout(paypal_email,amount_cents):
    client_id=os.environ.get('PAYPAL_CLIENT_ID','')
    secret=os.environ.get('PAYPAL_CLIENT_SECRET','')
    environment=os.environ.get('PAYPAL_ENVIRONMENT','sandbox').lower()
    if not client_id or not secret:
        return {'status':'completed','provider':'demo','provider_ref':'DEMO-'+secrets.token_hex(5)}
    base='https://api-m.sandbox.paypal.com' if environment=='sandbox' else 'https://api-m.paypal.com'
    try:
        token_response=requests.post(base+'/v1/oauth2/token',auth=(client_id,secret),headers={'Accept':'application/json','Accept-Language':'en_US'},data={'grant_type':'client_credentials'},timeout=20)
        token_response.raise_for_status()
        access_token=token_response.json()['access_token']
        batch_id='BRIGHTHOPE-'+secrets.token_hex(12)
        payload={'sender_batch_header':{'sender_batch_id':batch_id,'email_subject':'Your BrightHope payout','email_message':'Your BrightHope payout has been sent.'},'items':[{'recipient_type':'EMAIL','receiver':paypal_email,'note':'BrightHope earnings payout','sender_item_id':batch_id[:24],'amount':{'value':f'{amount_cents/100:.2f}','currency':'USD'}}]}
        payout_response=requests.post(base+'/v1/payments/payouts',headers={'Authorization':'Bearer '+access_token,'Content-Type':'application/json'},json=payload,timeout=20)
        payout_response.raise_for_status()
        body=payout_response.json()
        return {'status':'pending','provider':environment,'provider_ref':body.get('batch_header',{}).get('payout_batch_id',batch_id)}
    except requests.RequestException as exc:
        return {'status':'failed','provider':environment,'provider_ref':'', 'error':str(exc)}

if __name__=='__main__':app.run(host='127.0.0.1',port=4173,debug=False)
