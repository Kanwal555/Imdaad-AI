import html, os, time
import requests, streamlit as st

API = os.getenv("IMDAAD_API", "http://127.0.0.1:8000")
st.set_page_config(page_title="Imdaad AI", page_icon="🤝", layout="wide")
nice = lambda s: s.replace("_", " ").capitalize()
esc = lambda s: html.escape(str(s)).replace("\n", "<br>")   # everything shown as HTML goes through this
ICON = {"food": "🍚", "water": "💧", "shelter": "⛺", "clothing": "🧥", "search_and_rescue": "🛟", "medical_help": "🩺", "medical_products": "💊"}

st.html("""<style>
.block-container{max-width:1120px;padding-top:5rem;padding-bottom:4rem}
h1{font-weight:800!important;letter-spacing:-.02em;text-wrap:balance}
.lead{font-size:1.1rem;color:#47625E;max-width:60ch;margin:0 0 .5rem}
.card{background:#fff;border:1px solid #CFDDDA;border-radius:14px;padding:1.15rem 1.25rem}
.hero{background:#0B3B35;color:#fff;border-radius:16px;padding:1.4rem 1.5rem;margin-bottom:1rem}
.hero h2{color:#fff;margin:0 0 .25rem;padding:0;font-size:1.6rem;font-weight:700;line-height:1.25}.hero p{margin:0;color:#C4DDD8}
.hero b{color:#fff;font-variant-numeric:tabular-nums}
.steps{display:grid;grid-template-columns:repeat(4,1fr);gap:.6rem;margin-top:1.25rem}
.steps div{border-top:4px solid #2F655D;padding-top:.5rem;color:#A9C9C3;font-size:.92rem}
.steps .on{border-color:#FFC24B;color:#fff;font-weight:600}
.pill{display:inline-block;border-radius:99px;padding:.18rem .7rem;font-size:.86rem;font-weight:600;background:#E4EEEC;color:#24504A;margin:.12rem .25rem .12rem 0;white-space:nowrap}
.good{background:#D3F0DF;color:#0B5A35}.warn{background:#FFEBC2;color:#6E4700}.bad{background:#FFDCD6;color:#8E1F10}.mute{background:#EBEFEE;color:#566966}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(250px,1fr));gap:.8rem;margin:.4rem 0 1rem}
.card h4{margin:0 0 .15rem;padding:0;font-size:1.05rem;font-weight:700}.sub{color:#566966;font-size:.92rem;margin:0 0 .6rem}
.win{border:2px solid #0A6A5C}
.sec{font-weight:700;font-size:1.15rem;margin:1.1rem 0 .4rem}
.next{display:grid;gap:1.1rem}.next div{display:grid;grid-template-columns:2rem 1fr;gap:.7rem}
.next i{font-style:normal;font-weight:700;background:#0A6A5C;color:#fff;border-radius:50%;width:2rem;height:2rem;display:grid;place-items:center}
.next p{margin:0;color:#47625E}.next b{display:block;color:#12302D}
.log{border-left:2px solid #CFDDDA;margin-left:.3rem;padding-left:1rem;display:grid;gap:.75rem}.log time{color:#566966;font-size:.85rem;margin-right:.5rem}
.stats{display:grid;grid-template-columns:repeat(3,1fr);gap:.8rem;margin:.6rem 0 1rem}.stats b{display:block;font-size:1.9rem;font-weight:800;line-height:1.1;font-variant-numeric:tabular-nums}.stats span{color:#566966}
.tw{overflow-x:auto;background:#fff;border:1px solid #CFDDDA;border-radius:14px}
.tw table{border-collapse:collapse;width:100%;font-size:.92rem}.tw th{text-align:left;color:#47625E;font-weight:600;padding:.7rem .8rem;border-bottom:1px solid #CFDDDA;vertical-align:bottom}
.tw td{padding:.65rem .8rem;border-bottom:1px solid #E7EEEC;white-space:nowrap}.tw tr:last-child td{border:0}.tw small{display:block;color:#566966}
.tw .m td,.tw .m th{padding-left:.45rem;padding-right:.45rem}.tw .m td:first-child,.tw .m th:first-child{padding-left:1rem}.tw .m .pill{padding:.15rem .55rem;font-size:.82rem;margin:0}
[data-testid=stForm],[class*=st-key-box]{background:#fff}
.quote{font-size:1.08rem;margin:.6rem 0;overflow-wrap:anywhere}
.who{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:.8rem;margin:.5rem 0}.who span{display:block;color:#566966;font-size:.86rem}.who b{overflow-wrap:anywhere}
.bar{background:#E4EEEC;border-radius:99px;height:10px;min-width:120px}.bar i{display:block;height:10px;border-radius:99px;background:#0A6A5C}
@media(max-width:640px){.steps{grid-template-columns:1fr 1fr}.stats b{font-size:1.5rem}.block-container{padding-top:4rem}}
</style>""")

def call(method, path, body=None):
    h = {"Authorization": "Bearer " + st.session_state.get("token", "")}
    try: r = requests.request(method, API + path, json=body, headers=h, timeout=30)
    except requests.RequestException: st.error("The server is not running. Start the project with run.py."); st.stop()
    if r.ok: return r.json()
    d = r.json().get("detail", "Something went wrong") if "json" in r.headers.get("content-type", "") else "Something went wrong"
    if r.status_code == 401 and path != "/login": st.session_state.pop("token", None)
    if not isinstance(d, str): d = f"{nice(str(d[0]['loc'][-1]))}: {d[0]['msg'].replace('Value error, ', '')}"
    st.error(d); return None

if not st.session_state.get("meta"): st.session_state.meta = call("GET", "/meta")
M = st.session_state.meta
pill = lambda t, c="": f'<span class="pill {c}">{esc(t)}</span>'
need_pills = lambda ns: "".join(pill(f"{ICON.get(n, '')} {nice(n)}") for n in ns)
URG = {"High": "bad", "Medium": "warn", "Normal": "good"}
STATE = {"processing": ("Reading your message", "This takes a few seconds.", 1), "needs_info": ("What do you need?", "We could not tell from your message. Please choose below.", 1),
         "contacting_ngos": ("Waiting for an NGO to accept", "We sent your request to the best matches. The first to accept will help you.", 2),
         "waiting_for_stock": ("Still looking for an NGO", "No NGO has enough stock right now. We try again when stock is updated.", 1),
         "help_assigned": ("An NGO has accepted your request", "They now have your contact details and location.", 3), "delivered": ("Help delivered", "The NGO marked your request as delivered.", 4)}
OFFER = {"pending": ("Waiting for reply", "warn"), "accepted": ("Accepted", "good"), "rejected": ("Could not help", "mute"), "dropped": ("Closed, another NGO accepted", "mute"), "expired": ("No reply", "mute")}
NEED = {"open": ("Looking", "warn"), "assigned": ("NGO assigned", "good"), "on_the_way": ("On the way", "good"), "delivered": ("Delivered", "good")}

@st.fragment(run_every=5)
def status_view(tid, pin):
    d = call("POST", "/track", {"tracking": tid, "pin": pin})
    if not d: return
    head, sub, n = STATE[d["state"]]
    if any(x["status"] == "on_the_way" for x in d["needs"]): head = "Help is on the way"
    steps = "".join(f'<div class="{"on" if i < n else ""}">{s}</div>' for i, s in enumerate(["Request received", "NGOs contacted", "NGO accepted", "Help delivered"]))
    st.html(f'<div class="hero"><h2>{head}</h2><p>{sub} Tracking ID: <b>{esc(tid.upper())}</b></p><div class="steps">{steps}</div></div>')
    if d["state"] == "needs_info":
        pick = st.pills("Choose everything you need", M["needs"], selection_mode="multi", format_func=lambda x: f"{ICON[x]} {nice(x)}")
        if st.button("Send", type="primary") and pick and call("POST", "/pick-needs", {"tracking": tid, "pin": pin, "needs": pick}): st.rerun(scope="fragment")
        return
    if d["needs"]:
        st.html('<div class="sec">What you need</div>' + pill(f"{d['urgency']} urgency", URG.get(d["urgency"], "")) + pill(f"About {d['people']} people") + '<div class="grid" style="margin-top:.7rem">' + "".join(
            f'<div class="card"><h4>{ICON[x["need"]]} {nice(x["need"])}</h4><p class="sub">{esc(x["ngo"]) + "<br>" + esc(x["ngo_phone"]) if x["ngo"] else "No NGO yet"}</p>{pill(*NEED[x["status"]])}</div>' for x in d["needs"]) + "</div>")
    if d["offers"]:
        st.html('<div class="sec">NGOs we contacted</div><div class="grid">' + "".join(
            f'<div class="card {"win" if o["status"] == "accepted" else ""}"><h4>{esc(o["name"])}</h4><p class="sub">{esc(o["city"])}, {o["km"]} km away</p>{need_pills(o["covers"].split(","))}<div style="margin-top:.6rem">{pill(*OFFER[o["status"]])}</div></div>' for o in d["offers"]) + "</div>")
    with st.expander("See what the AI agent did"):
        st.html('<div class="log">' + "".join(f'<div><time>{time.strftime("%H:%M", time.localtime(l["at"]))}</time><b>{esc(l["step"])}</b><br>{esc(l["detail"])}</div>' for l in d["log"]) + "</div>")
        st.html(f'<div class="sec">The only text the AI read</div><div class="card">{esc(d["ai_saw"])}</div>')

def page_help():
    if "last" in st.session_state:
        status_view(*st.session_state.last)
        if st.button("Send another request"): st.session_state.pop("last"); st.rerun()
        return
    st.title("Tell us what happened")
    st.html('<p class="lead">Write in English or Roman Urdu. We find NGOs that can help and contact them for you.</p>')
    left, right = st.columns([5, 3], gap="large")
    with left, st.form("help"):
        msg = st.text_area("Your message", placeholder="Ghar doob gaya hai, hum 6 log hain. Khana aur peene ka pani chahiye.", height=130)
        a, b = st.columns(2); name = a.text_input("Name"); phone = b.text_input("Phone", placeholder="03001234567")
        city = a.selectbox("Nearest city", M["cities"]); addr = b.text_input("Address or landmark")
        go = st.form_submit_button("Ask for help", type="primary", width="stretch")
    with right:
        st.html("""<div class="card next"><div><i>1</i><p><b>We read your message</b>Our AI works out what you need.</p></div><div><i>2</i><p><b>We contact NGOs</b>Only those with enough stock, nearest first where possible.</p></div>
        <div><i>3</i><p><b>One NGO accepts</b>It gets your details and brings help.</p></div></div>""")
        st.html('<div class="card" style="background:#E4EEEC"><h4>🔒 Your details stay private</h4><p class="sub" style="margin:0">The AI never gets your name, phone or address fields. Only an NGO that accepts your request can see them.</p></div>')
    if go:
        r = call("POST", "/requests", {"name": name, "phone": phone, "city": city, "address": addr, "message": msg})
        if r: st.session_state.last = (r["tracking"], "".join(filter(str.isdigit, phone))[-4:]); st.rerun()

def page_track():
    st.title("Track my request")
    with st.form("track"):
        a, b, c = st.columns([3, 2, 1], vertical_alignment="bottom")
        t = a.text_input("Tracking ID", placeholder="IMD-XXXXXXXX"); p = b.text_input("Last 4 digits of your phone", max_chars=4)
        if c.form_submit_button("Show status", type="primary", width="stretch"): st.session_state.tr = (t.strip(), p)
    if "tr" in st.session_state: status_view(*st.session_state.tr)

@st.fragment(run_every=5)
def inbox():
    g = call("GET", "/me")
    if not g: return
    st.html(f'<div class="sec">New requests ({len(g["incoming"])})</div>')
    if not g["incoming"]: st.html('<div class="card sub">No new requests. New ones appear here by themselves.</div>')
    for o in g["incoming"]:
        with st.container(border=True, key=f"box-o{o['id']}"):
            dup = pill(f"Possible duplicate, {o['dup_score']:.0%} similar", "warn") if o["dup_score"] else ""
            st.html(pill(f"{o['urgency']} urgency", URG.get(o["urgency"], "")) + pill(f"About {o['people']} people") + pill(f"{o['city']}, {o['km']} km") + dup +
                    f'<div class="quote">{esc(o["text"])}</div><p class="sub" style="margin:0 0 .2rem">Needed from you</p>{need_pills(o["covers"].split(","))}')
            a, b, _ = st.columns([1, 1, 3])
            if a.button("Accept", key=f"a{o['id']}", type="primary", width="stretch") and call("POST", f"/offers/{o['id']}", {"accept": True}): st.rerun()
            if b.button("Reject", key=f"r{o['id']}", width="stretch") and call("POST", f"/offers/{o['id']}", {"accept": False}): st.rerun(scope="fragment")
    st.html(f'<div class="sec">My cases ({len(g["cases"])})</div>')
    if not g["cases"]: st.html('<div class="card sub">Requests you accept will show here.</div>')
    for k in g["cases"]:
        with st.container(border=True, key=f"box-c{k['id']}"):
            body = f'<h4 style="margin:0 0 .4rem;padding:0">{esc(k["tracking"])}</h4>' + pill(*NEED[k["status"]]) + need_pills(k["needs"].split(","))
            if "contact" not in k: st.html(body + '<p class="sub" style="margin:.5rem 0 0">Contact details are hidden again.</p>'); continue
            p = k["contact"]
            st.html(body + f'<div class="who"><div><span>Name</span><b>{esc(p["name"])}</b></div><div><span>Phone</span><b>{esc(p["phone"])}</b></div><div><span>Location</span><b>{esc(p["address"])}, {esc(k["city"])}</b></div></div><div class="quote">{esc(p["message"])}</div>')
            a, b, _ = st.columns([1, 1, 3])
            if k["status"] == "assigned" and a.button("On the way", key=f"w{k['id']}", width="stretch") and call("POST", f"/cases/{k['id']}/progress", {"status": "on_the_way"}): st.rerun(scope="fragment")
            if b.button("Delivered", key=f"d{k['id']}", type="primary", width="stretch") and call("POST", f"/cases/{k['id']}/progress", {"status": "delivered"}): st.rerun(scope="fragment")

def all_ngos():
    rows = call("GET", "/ngos") or []
    st.html('<div class="stats">' + "".join(f'<div class="card"><b>{v}</b><span>{t}</span></div>' for v, t in [(len(rows), "NGOs"), (sum(r["active"] for r in rows), "Active cases"), (sum(r["helped"] for r in rows), "Cases delivered")]) + "</div>")
    a, b = st.columns(2); fc = a.selectbox("City", ["All"] + sorted({r["city"] for r in rows})); fn = b.selectbox("Service", ["All"] + M["needs"], format_func=nice)
    rows = [r for r in rows if fc in ("All", r["city"]) and (fn == "All" or r["stock"][fn] != "Out")]
    if not rows: st.info("No NGO matches these filters."); return
    lvl = {"Available": "good", "Low": "warn", "Out": "mute"}
    st.html('<div class="tw"><table class="m"><tr><th>NGO</th>' + "".join(f"<th>{ICON[n]}<br>{nice(n)}</th>" for n in M["needs"]) + "<th>Cases</th></tr>" + "".join(
        f'<tr><td><b>{esc(r["name"])}</b><small>{esc(r["city"])}, {esc(r["phone"])}</small><small>{"Stock confirmed" if r["confirmed"] else "Old stock, not confirmed"}</small></td>' +
        "".join(f'<td>{pill(r["stock"][n], lvl[r["stock"][n]])}</td>' for n in M["needs"]) + f'<td>{r["active"]} active<small>{r["helped"]} delivered</small></td></tr>' for r in rows) + "</table></div>")

def my_ngo():
    if "token" not in st.session_state:
        _, mid, _ = st.columns([1, 2, 1])
        with mid, st.form("login"):
            st.subheader("NGO login"); u = st.text_input("Username"); p = st.text_input("Password", type="password")
            if st.form_submit_button("Log in", type="primary", width="stretch"):
                r = call("POST", "/login", {"username": u, "password": p})
                if r: st.session_state.token = r["token"]; st.rerun()
        return
    g = call("GET", "/me")
    if not g: return
    a, b = st.columns([5, 1], vertical_alignment="center")
    a.html(f'<div style="font-size:1.5rem;font-weight:800">{esc(g["name"])}</div><div class="sub" style="margin:0">{esc(g["city"])}, {esc(g["phone"])}</div>')
    if b.button("Log out", width="stretch"): call("POST", "/logout"); st.session_state.pop("token", None); st.rerun()
    left, right = st.columns([5, 3], gap="large")
    with left: inbox()
    with right:
        st.html('<div class="sec">My resources</div>')
        with st.form("stock"):
            st.caption("How many people can you help with each item?")
            new = {n: st.number_input(f"{ICON[n]} {nice(n)}", 0, 1_000_000, g["stock"][n]) for n in M["needs"]}
            if st.form_submit_button("Update resources", type="primary", width="stretch") and call("PUT", "/me/stock", {"stock": new}): st.success("Resources updated.")

def page_ngo():
    st.title("NGO dashboard")
    t1, t2 = st.tabs(["All NGOs", "My NGO"])
    with t1: all_ngos()
    with t2: my_ngo()

def page_about():
    st.title("About the AI"); m = M["metrics"]
    st.html('<p class="lead">We trained our own model with TF-IDF and One-vs-Rest Logistic Regression. No outside AI service is used.</p><div class="stats">' + "".join(
        f'<div class="card"><b>{v}</b><span>{t}</span></div>' for v, t in [(f"{m['train_messages']:,}", "Training messages"), (f"{m['test_messages']:,}", "Test messages"), (m["micro_f1"], "Overall test score (micro F1)")]) + "</div>")
    st.html('<div class="tw"><table><tr><th>Need</th><th>F1 score</th><th></th><th>Precision</th><th>Recall</th><th>Test examples</th></tr>' + "".join(
        f'<tr><td>{ICON[n]} {nice(n)}</td><td><b>{v["f1"]:.2f}</b></td><td><div class="bar"><i style="width:{v["f1"]*100:.0f}%"></i></div></td><td>{v["precision"]:.2f}</td><td>{v["recall"]:.2f}</td><td>{v["support"]}</td></tr>' for n, v in m["per_need"].items()) + "</table></div>")
    st.caption("Scores are for English messages. Roman Urdu uses a small hand-written set plus keywords. The AI can make mistakes, so NGOs review every request.")

st.logo("logo.svg", size="large")
st.navigation([st.Page(page_help, title="Get help", icon=":material/sos:", default=True), st.Page(page_track, title="Track my request", icon=":material/search:", url_path="track"),
               st.Page(page_ngo, title="NGO dashboard", icon=":material/volunteer_activism:", url_path="ngo"), st.Page(page_about, title="About the AI", icon=":material/info:", url_path="about")], position="top").run()
