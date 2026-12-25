"""Imdaad agent: understand -> plan -> contact NGOs -> watch -> re-plan, with no user effort.
It uses connect(agent=True), so SQLite itself refuses to show it names, phones or addresses."""
import time
from . import ai
from .config import NEEDS, OFFER_MINUTES, TOP_K
from .db import connect

def log(c, rid, step, detail): c.execute("INSERT INTO agent_log(request_id,step,detail,at) VALUES(?,?,?,?)", (rid, step, detail, time.time()))
nice = lambda ns: ", ".join(n.replace("_", " ") for n in ns)

def understand(rid):
    with connect(agent=True) as c:
        r = c.execute("SELECT * FROM requests WHERE id=?", (rid,)).fetchone()
        others = [(o["id"], o["text"]) for o in c.execute("SELECT id,text FROM requests WHERE id<>? AND city=? AND created>?", (rid, r["city"], time.time() - 172800))]
    needs, urg, ppl = ai.classify(r["text"]), ai.urgency(r["text"]), ai.people(r["text"])
    dup, score = ai.find_duplicate(r["text"], others)
    with connect(agent=True) as c:
        c.execute("UPDATE requests SET urgency=?,people=?,dup_of=?,dup_score=? WHERE id=?", (urg, ppl, dup, score, rid))
        for n, p in needs.items(): c.execute("INSERT OR IGNORE INTO request_needs(request_id,need,confidence) VALUES(?,?,?)", (rid, n, p))
        log(c, rid, "Understand", f"Needs: {nice(needs) or 'not clear'}. Urgency: {urg}. People: about {ppl}.")
        if dup: log(c, rid, "Duplicate check", f"Looks {score:.0%} similar to an earlier request. Flagged for human review.")
        if not needs: log(c, rid, "Ask user", "Could not tell what is needed, so the user must pick.")
    dispatch(rid)

def dispatch(rid):
    with connect(agent=True) as c: _dispatch(c, rid)

def _dispatch(c, rid):
    r = c.execute("SELECT * FROM requests WHERE id=?", (rid,)).fetchone()
    needs = [x["need"] for x in c.execute("SELECT need FROM request_needs WHERE request_id=? AND status='open'", (rid,))]
    if not needs or c.execute("SELECT 1 FROM offers WHERE request_id=? AND status='pending'", (rid,)).fetchone(): return
    said_no = {x[0] for x in c.execute("SELECT ngo_id FROM offers WHERE request_id=? AND status='rejected'", (rid,))}
    expired = {x[0] for x in c.execute("SELECT ngo_id FROM offers WHERE request_id=? AND status='expired'", (rid,))}
    ngos = []
    for g in c.execute("SELECT id,name,city FROM ngos").fetchall():
        if g["id"] in said_no: continue
        st = c.execute("SELECT need,qty,updated FROM stock WHERE ngo_id=?", (g["id"],)).fetchall()
        active = c.execute("SELECT count(DISTINCT request_id) FROM request_needs WHERE ngo_id=? AND status IN('assigned','on_the_way')", (g["id"],)).fetchone()[0]
        ngos.append({"id": g["id"], "name": g["name"], "city": g["city"], "stock": {s["need"]: s["qty"] for s in st}, "active": active,
                     "stock_age_h": (time.time() - max(s["updated"] for s in st)) / 3600, "expired_before": g["id"] in expired})
    ranked = ai.rank_ngos(needs, r["people"], r["city"], ngos)
    # top NGOs first, then make sure every need has at least one NGO contacted
    chosen = ranked[:TOP_K]
    for n in needs:
        if not any(n in x["covers"] for x in chosen):
            extra = next((x for x in ranked if n in x["covers"]), None)
            if extra: chosen.append(extra)
            else: log(c, rid, "Shortage", f"No NGO has enough {nice([n])} right now. Will retry when stock is updated.")
    for x in chosen:
        c.execute("INSERT INTO offers(request_id,ngo_id,covers,score,km,created) VALUES(?,?,?,?,?,?)", (rid, x["ngo_id"], ",".join(x["covers"]), x["score"], x["km"], time.time()))
    if chosen: log(c, rid, "Contact NGOs", "Request sent to " + "; ".join(f"{x['name']} ({x['km']} km, {nice(x['covers'])})" for x in chosen))

def answer(offer_id, ngo_id, accept):
    """First NGO to accept wins; the lock taken by BEGIN IMMEDIATE makes this race-safe."""
    with connect(agent=True) as c:
        o = c.execute("SELECT * FROM offers WHERE id=? AND ngo_id=?", (offer_id, ngo_id)).fetchone()
        if not o: return "not_found"
        if o["status"] != "pending": return "closed"
        rid = o["request_id"]; ngo = c.execute("SELECT name FROM ngos WHERE id=?", (ngo_id,)).fetchone()[0]
        if not accept:
            c.execute("UPDATE offers SET status='rejected' WHERE id=?", (offer_id,)); log(c, rid, "NGO reply", f"{ngo} could not help.")
            _dispatch(c, rid); return "rejected"
        ppl = c.execute("SELECT people FROM requests WHERE id=?", (rid,)).fetchone()[0]; got = []
        for n in o["covers"].split(","):
            if not c.execute("SELECT 1 FROM request_needs WHERE request_id=? AND need=? AND status='open'", (rid, n)).fetchone(): continue
            if c.execute("UPDATE stock SET qty=qty-? WHERE ngo_id=? AND need=? AND qty>=?", (ppl, ngo_id, n, ppl)).rowcount:
                c.execute("UPDATE request_needs SET status='assigned',ngo_id=? WHERE request_id=? AND need=?", (ngo_id, rid, n)); got.append(n)
        if not got: return "no_stock"
        c.execute("UPDATE offers SET status='accepted' WHERE id=?", (offer_id,))
        k = c.execute("UPDATE offers SET status='dropped' WHERE request_id=? AND status='pending'", (rid,)).rowcount
        log(c, rid, "Accepted", f"{ngo} accepted: {nice(got)}. {k} other request(s) dropped automatically.")
        _dispatch(c, rid)   # any need still open goes to other NGOs
        return "accepted"

def watch():
    """Runs in the background: moves on when NGOs are silent, retries requests that are waiting."""
    with connect(agent=True) as c:
        late = c.execute("SELECT id,request_id FROM offers WHERE status='pending' AND created<?", (time.time() - OFFER_MINUTES * 60,)).fetchall()
        for o in late: c.execute("UPDATE offers SET status='expired' WHERE id=?", (o["id"],))
        for rid in {o["request_id"] for o in late}:
            log(c, rid, "No reply", "Time limit passed, looking again."); _dispatch(c, rid)

def retry_waiting():
    with connect(agent=True) as c:
        for r in c.execute("""SELECT DISTINCT request_id FROM request_needs n WHERE status='open' AND NOT EXISTS
                (SELECT 1 FROM offers o WHERE o.request_id=n.request_id AND o.status='pending')""").fetchall(): _dispatch(c, r[0])
