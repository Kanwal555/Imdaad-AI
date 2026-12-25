import csv, hashlib, hmac, os, sqlite3, time
from contextlib import contextmanager
from .config import NEEDS, ROOT

DB = os.getenv("IMDAAD_DB", str(ROOT / "imdaad.db"))
SCHEMA = """
CREATE TABLE IF NOT EXISTS ngos(id INTEGER PRIMARY KEY, username TEXT UNIQUE, name TEXT, city TEXT, phone TEXT, pw TEXT);
CREATE TABLE IF NOT EXISTS stock(ngo_id INT, need TEXT, qty INT CHECK(qty>=0), updated REAL, PRIMARY KEY(ngo_id,need));
CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY, ngo_id INT, expires REAL);
-- personal data: separate table, encrypted, the agent connection cannot read it
CREATE TABLE IF NOT EXISTS contacts(request_id INTEGER PRIMARY KEY, name TEXT, phone TEXT, address TEXT, message TEXT, pin TEXT);
CREATE TABLE IF NOT EXISTS requests(id INTEGER PRIMARY KEY, tracking TEXT UNIQUE, text TEXT, city TEXT, people INT, urgency TEXT, dup_of INT, dup_score REAL, created REAL);
CREATE TABLE IF NOT EXISTS request_needs(request_id INT, need TEXT, confidence REAL, status TEXT DEFAULT 'open', ngo_id INT, PRIMARY KEY(request_id,need));
CREATE TABLE IF NOT EXISTS offers(id INTEGER PRIMARY KEY, request_id INT, ngo_id INT, covers TEXT, score REAL, km INT, status TEXT DEFAULT 'pending', created REAL);
CREATE TABLE IF NOT EXISTS agent_log(id INTEGER PRIMARY KEY, request_id INT, step TEXT, detail TEXT, at REAL);
"""
def hash_pw(pw, salt=None):
    salt = salt or os.urandom(16).hex()
    return salt + "$" + hashlib.pbkdf2_hmac("sha256", pw.encode(), bytes.fromhex(salt), 200_000).hex()
def check_pw(pw, stored): return hmac.compare_digest(hash_pw(pw, stored.split("$")[0]), stored)

@contextmanager
def connect(agent=False):
    c = sqlite3.connect(DB, timeout=15, isolation_level=None); c.row_factory = sqlite3.Row
    if agent:  # the AI agent is blocked from personal data and credentials at database level
        def guard(action, a1, *_):
            return sqlite3.SQLITE_DENY if a1 in ("contacts", "sessions") or (action == sqlite3.SQLITE_READ and a1 == "ngos" and _[0] == "pw") else sqlite3.SQLITE_OK
        c.set_authorizer(guard)
    try:
        c.execute("BEGIN IMMEDIATE"); yield c; c.execute("COMMIT")
    except BaseException:
        if c.in_transaction: c.execute("ROLLBACK")
        raise
    finally: c.close()

def init():
    c = sqlite3.connect(DB); c.executescript(SCHEMA); c.close()
    with connect() as c:
        if c.execute("SELECT count(*) FROM ngos").fetchone()[0]: return
        with open(ROOT / "data/ngos.csv", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                i = c.execute("INSERT INTO ngos(username,name,city,phone,pw) VALUES(?,?,?,?,?)",
                              (r["username"], r["name"], r["city"], r["phone"], hash_pw(os.getenv("DEMO_PASSWORD", "demo123")))).lastrowid
                for n in NEEDS: c.execute("INSERT INTO stock VALUES(?,?,?,?)", (i, n, int(r[n]), time.time()))
