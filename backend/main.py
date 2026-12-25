import hashlib, json, re, secrets, threading, time
from contextlib import asynccontextmanager
from fastapi import BackgroundTasks, Depends, FastAPI, Header, HTTPException
from pydantic import BaseModel, Field, field_validator
from . import agent, ai, db, privacy
from .config import CITIES, NEEDS, ROOT, STALE_HOURS

stop = threading.Event()
def loop():
    while not stop.wait(15):
        try: agent.watch()
        except Exception as e: print("agent watch error:", type(e).__name__)

@asynccontextmanager
async def life(app):
    db.init(); ai._bundle(); stop.clear(); threading.Thread(target=loop, daemon=True).start(); yield; stop.set()
app = FastAPI(title="Imdaad AI", lifespan=life)
sha = lambda s: hashlib.sha256(s.encode()).hexdigest()

FAILS = {}
def guard(key):
    FAILS[key] = [t for t in FAILS.get(key, []) if t > time.time() - 300]
    if len(FAILS[key]) >= 5: raise HTTPException(429, "Too many wrong attempts. Try again in 5 minutes.")
def failed(key, code, msg): FAILS[key].append(time.time()); raise HTTPException(code, msg)

class NewRequest(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    phone: str
    city: str
    address: str = Field(min_length=3, max_length=300)
    message: str = Field(min_length=5, max_length=2000)
    @field_validator("phone")
    @classmethod
    def _p(cls, v):
        d = re.sub(r"\D", "", v)
        if not 10 <= len(d) <= 13: raise ValueError("Enter a valid phone number")
        return d
    @field_validator("city")
    @classmethod
    def _c(cls, v):
        if v not in CITIES: raise ValueError("Unknown city")
        return v
class Track(BaseModel): tracking: str; pin: str
class Pick(Track): needs: list[str]
class Login(BaseModel): username: str; password: str
class Stock(BaseModel): stock: dict[str, int]
class Answer(BaseModel): accept: bool
class Progress(BaseModel): status: str

# ---------- people asking for help ----------
@app.post("/requests")
def create(b: NewRequest, bg: BackgroundTasks):
    tid = "IMD-" + secrets.token_hex(4).upper()
    clean = privacy.redact(b.message, b.name, b.address)
    with db.connect() as c:
        rid = c.execute("INSERT INTO requests(tracking,text,city,created) VALUES(?,?,?,?)", (tid, clean, b.city, time.time())).lastrowid
        e = privacy.encrypt
        c.execute("INSERT INTO contacts VALUES(?,?,?,?,?,?)", (rid, e(b.name), e(b.phone), e(b.address), e(b.message), db.hash_pw(b.phone[-4:])))
    bg.add_task(agent.understand, rid)
    return {"tracking": tid}

def find(t):
    key = "t:" + t.tracking.strip().upper(); guard(key)
    with db.connect() as c:
        r = c.execute("SELECT r.*,k.pin FROM requests r JOIN contacts k ON k.request_id=r.id WHERE tracking=?", (key[2:],)).fetchone()
    if not r or not db.check_pw(t.pin, r["pin"]): failed(key, 404, "Tracking ID or last 4 digits are wrong.")
    return r

@app.post("/track")
def track(t: Track):
    r = find(t)
    with db.connect() as c:
        r = c.execute("SELECT * FROM requests WHERE id=?", (r["id"],)).fetchone()
        needs = [dict(x) for x in c.execute("SELECT need,status,name AS ngo,phone AS ngo_phone FROM request_needs LEFT JOIN ngos ON ngos.id=ngo_id WHERE request_id=?", (r["id"],))]
        offers = [dict(x) for x in c.execute("SELECT name,ngos.city,km,covers,status FROM offers JOIN ngos ON ngos.id=ngo_id WHERE request_id=? ORDER BY offers.id", (r["id"],))]
        logs = [dict(x) for x in c.execute("SELECT step,detail,at FROM agent_log WHERE request_id=? ORDER BY id", (r["id"],))]
    st = {n["status"] for n in needs}
    state = ("processing" if not logs else "needs_info") if not needs else "delivered" if st == {"delivered"} else \
        "help_assigned" if "open" not in st else "contacting_ngos" if any(o["status"] == "pending" for o in offers) else "waiting_for_stock"
    return {"state": state, "urgency": r["urgency"], "people": r["people"], "ai_saw": r["text"], "needs": needs, "offers": offers, "log": logs}

@app.post("/pick-needs")
def pick(p: Pick):
    r = find(p); good = [n for n in p.needs if n in NEEDS]
    if not good: raise HTTPException(422, "Pick at least one need")
    with db.connect() as c:
        if c.execute("SELECT 1 FROM request_needs WHERE request_id=?", (r["id"],)).fetchone(): raise HTTPException(409, "Needs are already set")
        for n in good: c.execute("INSERT INTO request_needs(request_id,need,confidence) VALUES(?,?,1)", (r["id"], n))
    agent.dispatch(r["id"]); return {"ok": True}

# ---------- NGOs ----------
def me(authorization: str = Header("")):
    with db.connect() as c:
        s = c.execute("SELECT ngo_id FROM sessions WHERE token=? AND expires>?", (sha(authorization.removeprefix("Bearer ")), time.time())).fetchone()
    if not s: raise HTTPException(401, "Please log in")
    return s[0]

@app.get("/ngos")
def ngos():
    """Public tab: stock is shown as a level, not exact numbers."""
    out = []
    with db.connect() as c:
        for g in c.execute("SELECT id,name,city,phone FROM ngos ORDER BY name").fetchall():
            st = c.execute("SELECT need,qty,updated FROM stock WHERE ngo_id=?", (g["id"],)).fetchall()
            cnt = lambda q: c.execute(f"SELECT count(DISTINCT request_id) FROM request_needs WHERE ngo_id=? AND status {q}", (g["id"],)).fetchone()[0]
            up = max(s["updated"] for s in st)
            out.append({"name": g["name"], "city": g["city"], "phone": g["phone"], "updated": up, "confirmed": time.time() - up < STALE_HOURS * 3600,
                        "stock": {s["need"]: "Out" if s["qty"] == 0 else "Low" if s["qty"] < 50 else "Available" for s in st},
                        "active": cnt("IN('assigned','on_the_way')"), "helped": cnt("='delivered'")})
    return out

@app.post("/login")
def login(b: Login):
    key = "l:" + b.username.strip().lower(); guard(key)
    with db.connect() as c:
        g = c.execute("SELECT id,pw FROM ngos WHERE username=?", (key[2:],)).fetchone()
        if g and db.check_pw(b.password, g["pw"]):
            tok = secrets.token_urlsafe(32); c.execute("INSERT INTO sessions VALUES(?,?,?)", (sha(tok), g["id"], time.time() + 8 * 3600)); return {"token": tok}
    failed(key, 401, "Wrong username or password.")

@app.post("/logout")
def logout(authorization: str = Header("")):
    with db.connect() as c: c.execute("DELETE FROM sessions WHERE token=?", (sha(authorization.removeprefix("Bearer ")),))
    return {"ok": True}

@app.get("/me")
def profile(ngo: int = Depends(me)):
    with db.connect() as c:
        g = dict(c.execute("SELECT username,name,city,phone FROM ngos WHERE id=?", (ngo,)).fetchone())
        g["stock"] = {s["need"]: s["qty"] for s in c.execute("SELECT need,qty FROM stock WHERE ngo_id=?", (ngo,))}
        # before accepting: city and redacted text only
        g["incoming"] = [dict(x) for x in c.execute("""SELECT o.id,o.covers,o.km,r.text,r.city,r.people,r.urgency,r.dup_score,r.created FROM offers o JOIN requests r ON r.id=o.request_id
            WHERE o.ngo_id=? AND o.status='pending' ORDER BY CASE r.urgency WHEN 'High' THEN 0 WHEN 'Medium' THEN 1 ELSE 2 END, r.created""", (ngo,))]
        g["cases"] = []
        for r in c.execute("""SELECT r.id,r.tracking,r.city,r.people,r.urgency,group_concat(n.need) needs,min(CASE n.status WHEN 'assigned' THEN 1 WHEN 'on_the_way' THEN 2 ELSE 3 END) status FROM request_needs n JOIN requests r ON r.id=n.request_id
                WHERE n.ngo_id=? GROUP BY r.id ORDER BY r.id DESC""", (ngo,)).fetchall():
            d = dict(r); d["status"] = ("assigned", "on_the_way", "delivered")[d["status"] - 1]
            if d["status"] != "delivered":   # contact is visible only while the case is active
                k = c.execute("SELECT name,phone,address,message FROM contacts WHERE request_id=?", (d["id"],)).fetchone()
                d["contact"] = {f: privacy.decrypt(k[f]) for f in k.keys()}
            g["cases"].append(d)
    return g

@app.put("/me/stock")
def set_stock(b: Stock, ngo: int = Depends(me)):
    if any(n not in NEEDS or not 0 <= q <= 1_000_000 for n, q in b.stock.items()): raise HTTPException(422, "Invalid stock")
    with db.connect() as c:
        for n, q in b.stock.items(): c.execute("UPDATE stock SET qty=?,updated=? WHERE ngo_id=? AND need=?", (q, time.time(), ngo, n))
    agent.retry_waiting(); return {"ok": True}

@app.post("/offers/{oid}")
def answer(oid: int, b: Answer, ngo: int = Depends(me)):
    res = agent.answer(oid, ngo, b.accept)
    if res == "not_found": raise HTTPException(404, "Request not found")
    if res == "closed": raise HTTPException(409, "Another NGO has already taken this request.")
    if res == "no_stock": raise HTTPException(409, "Not enough stock. Update your resources first.")
    return {"result": res}

@app.post("/cases/{rid}/progress")
def progress(rid: int, b: Progress, ngo: int = Depends(me)):
    if b.status not in ("on_the_way", "delivered"): raise HTTPException(422, "Invalid status")
    with db.connect() as c:
        n = c.execute("UPDATE request_needs SET status=? WHERE request_id=? AND ngo_id=? AND status<>'delivered'", (b.status, rid, ngo)).rowcount
        if not n: raise HTTPException(404, "Case not found")
        agent.log(c, rid, "Progress", f"NGO update: {b.status.replace('_', ' ')}.")
    return {"ok": True}

@app.get("/meta")
def meta(): return {"cities": list(CITIES), "needs": NEEDS, "metrics": json.loads((ROOT / "model/metrics.json").read_text())}
