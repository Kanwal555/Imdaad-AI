import os, sqlite3, tempfile, threading
os.environ["IMDAAD_DB"] = os.path.join(tempfile.mkdtemp(), "t.db")
import pytest
from fastapi.testclient import TestClient
from backend import agent, ai, db, privacy
from backend.main import app

@pytest.fixture(scope="module")
def cl():
    with TestClient(app) as c: yield c
def ask(cl, msg, city="Karachi"):
    r = cl.post("/requests", json=dict(name="Bilal Ahmed", phone="0300-1234567", city=city, address="Near Jamia Masjid", message=msg)); assert r.status_code == 200, r.text
    return {"tracking": r.json()["tracking"], "pin": "4567"}
def auth(cl, u): return {"Authorization": "Bearer " + cl.post("/login", json={"username": u, "password": "demo123"}).json()["token"]}
def pending(t): 
    with db.connect() as c: return [tuple(x) for x in c.execute("SELECT o.id,username FROM offers o JOIN ngos n ON n.id=ngo_id JOIN requests r ON r.id=request_id WHERE tracking=? AND o.status='pending'", (t["tracking"],))]

def test_full_flow_privacy_and_drop(cl):
    t = ask(cl, "Bilal here 03001234567 Near Jamia Masjid, hum 6 log hain, khana aur peene ka pani chahiye")
    d = cl.post("/track", json=t).json()
    assert {n["need"] for n in d["needs"]} == {"food", "water"} and d["people"] == 6
    for s in ("Bilal", "1234567", "Jamia"): assert s not in d["ai_saw"] and s not in str(d["log"])
    offers = pending(t); assert len(offers) == 3
    (o1, u1), (o2, u2) = offers[:2]; h1, h2 = auth(cl, u1), auth(cl, u2)
    before = cl.get("/me", headers=h1).json(); assert before["incoming"] and "Bilal" not in str(before)
    assert cl.post(f"/offers/{o1}", json={"accept": True}, headers=h2).status_code == 404   # not their offer
    assert cl.post(f"/offers/{o1}", json={"accept": True}, headers=h1).status_code == 200
    assert not pending(t) and cl.post(f"/offers/{o2}", json={"accept": True}, headers=h2).status_code == 409
    me1 = cl.get("/me", headers=h1).json(); assert me1["cases"][0]["contact"]["name"] == "Bilal Ahmed" and me1["stock"]["food"] == before["stock"]["food"] - 6
    assert "Bilal" not in str(cl.get("/me", headers=h2).json())
    rid = me1["cases"][0]["id"]
    assert cl.post(f"/cases/{rid}/progress", json={"status": "delivered"}, headers=h2).status_code == 404
    cl.post(f"/cases/{rid}/progress", json={"status": "delivered"}, headers=h1)
    assert "contact" not in cl.get("/me", headers=h1).json()["cases"][0] and cl.post("/track", json=t).json()["state"] == "delivered"

def test_agent_cannot_read_contacts(cl):
    for q in ("SELECT name FROM contacts", "SELECT pw FROM ngos", "SELECT * FROM sessions"):
        with pytest.raises(sqlite3.DatabaseError):
            with db.connect(agent=True) as c: c.execute(q).fetchall()
    raw = open(os.environ["IMDAAD_DB"], "rb").read(); assert b"Bilal" not in raw and b"3001234567" not in raw

def test_reject_moves_to_next(cl):
    t = ask(cl, "tent chahiye ghar gir gaya", "Lahore"); first = pending(t)
    for o, u in first: cl.post(f"/offers/{o}", json={"accept": False}, headers=auth(cl, u))
    nxt = pending(t); assert nxt and not {u for _, u in nxt} & {u for _, u in first}

def test_expiry_and_retry(cl):
    t = ask(cl, "need food and blankets", "Swat"); old = {o for o, _ in pending(t)}
    with db.connect() as c: c.execute("UPDATE offers SET created=0 WHERE status='pending'")
    agent.watch(); assert pending(t) and not old & {o for o, _ in pending(t)}

def test_shortage_then_stock_update(cl):
    t = ask(cl, "450 log phans gaye hain, rescue team bhejein", "Sukkur"); assert cl.post("/track", json=t).json()["state"] == "waiting_for_stock"
    cl.put("/me/stock", json={"stock": {"search_and_rescue": 900}}, headers=auth(cl, "indus")); assert [u for _, u in pending(t)] == ["indus"]

def test_only_one_winner(cl):
    t = ask(cl, "food needed for 4 people", "Multan"); offers = pending(t)
    with db.connect() as c: ids = {u: c.execute("SELECT id FROM ngos WHERE username=?", (u,)).fetchone()[0] for _, u in offers}
    res = []; th = [threading.Thread(target=lambda o=o, u=u: res.append(agent.answer(o, ids[u], True))) for o, u in offers]
    [x.start() for x in th]; [x.join() for x in th]; assert res.count("accepted") == 1

def test_unclear_and_lockout(cl):
    t = ask(cl, "assalam o alaikum shukriya"); assert cl.post("/track", json=t).json()["state"] == "needs_info"
    assert cl.post("/pick-needs", json={**t, "needs": ["food"]}).status_code == 200 and pending(t)
    codes = [cl.post("/track", json={**t, "pin": "0000"}).status_code for _ in range(6)]; assert codes[-1] == 429
    assert cl.get("/me").status_code == 401

# written separately from the training phrases
@pytest.mark.parametrize("msg,want", [
    ("Hamare gaon mein selab hai, teen din se bachon ne kuch nahi khaya", {"food"}),
    ("We are trapped on the roof and my mother is bleeding", {"search_and_rescue", "medical_help"}),
    ("Selab ka pani ghar mein aa gaya, tent aur kambal chahiye", {"shelter", "clothing"}),
    ("pani chahiye", {"water"}), ("My father needs insulin", {"medical_products"}),
    ("sardi bohat hai raat ko garam kapron ki zaroorat hai", {"clothing"}),
    ("barish ho rahi hai sarak band hai", set())])
def test_messages(msg, want):
    got = set(ai.classify(msg)); print(msg, got); assert want <= got and len(got - want) <= 1
