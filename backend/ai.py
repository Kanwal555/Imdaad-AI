"""AI skills used by the agent. Input is always redacted text, never contact details."""
import math, re
from functools import lru_cache
import joblib, sklearn
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from .config import CITIES, NEEDS, ROOT, STALE_HOURS

@lru_cache(1)
def _bundle():
    path = ROOT / "model/needs.pkl"
    try:
        b = joblib.load(path)
        if b["sklearn"] == sklearn.__version__: return b
    except Exception: pass
    print("Training the model for this computer (one time only)...")
    import train_model; train_model.main()
    return joblib.load(path)

# Safety net for very clear words, in Roman Urdu, Urdu and English
KEYWORDS = {
    "food": r"\b(khana|khane ko|rashan|ration|bhook\w*|bhuk\w*|aata|(kuch|khana) nah?i? kha\w+|food|hungry)\b|کھانا|راشن",
    "water": r"\b(drinking water|clean water|need water|peene ka pa+ni|saaf pa+ni|pyas\w*|thirsty)\b|\bpa+ni\s+(aur \w+ )?(chahiye|chahye|bhej\w*)|پینے کا پانی|پانی چاہیے",
    "shelter": r"\b(tents?|khaim\w*|shelter|homeless|ghar (gir|doob|toot)\w*|chhat gir\w*)\b|خیمہ",
    "clothing": r"\b(kapr[ae]\w*|kapd[ae]\w*|kambal|blankets?|clothes|clothing)\b|کپڑے|کمبل",
    "search_and_rescue": r"\b(phans\w*|phas\w*|trapped|stranded|rescue|malb[ae]\w*|kashti)\b|پھنس",
    "medical_help": r"\b(doctor|zakhmi|injured|ambulance|bleeding|bemar|bimar)\b|ڈاکٹر|زخمی",
    "medical_products": r"\b(daw[ae]i\w*|dawa|medicines?|insulin|bandages?|first aid)\b|دوائی",
}
def classify(text):
    b = _bundle(); probs = b["model"].predict_proba([text])[0]; out = {}
    for n, p, t in zip(NEEDS, probs, b["thresholds"]):
        if re.search(KEYWORDS[n], text, re.I): out[n] = round(max(float(p), 0.9), 2)
        elif p >= t: out[n] = round(float(p), 2)
    return out

HIGH = r"\b(trapped|bleeding|dying|unconscious|drowning|phans\w*|malb[ae]\w*|khoon|behosh|doob rah\w*|zakhmi|insulin|critical|sos)\b|پھنس|زخمی"
MED = r"\b(urgent|asap|jaldi|foran|emergency|injured|child\w*|baby|bach\w*|elderly|pregnant|bukhar|days)\b|فوری"
def urgency(text): return "High" if re.search(HIGH, text, re.I) else "Medium" if re.search(MED, text, re.I) else "Normal"

def people(text):
    m = re.search(r"(\d{1,3})\s*(log|people|persons?|afra+d|members|bach\w*|child\w*)\b", text, re.I) or re.search(r"family of (\d{1,3})", text, re.I)
    return min(max(int(m.group(1)), 1), 500) if m else 5

def find_duplicate(text, others, limit=0.8):
    """others = [(request_id, redacted_text)]. A signal for the human reviewer, not proof."""
    if not others: return None, 0.0
    m = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5)).fit_transform([text] + [o[1] for o in others])
    s = cosine_similarity(m[0], m[1:])[0]; i = int(s.argmax())
    return (others[i][0], round(float(s[i]), 2)) if s[i] >= limit else (None, 0.0)

def distance_km(a, b):
    (la, lo), (lb, lp) = [tuple(map(math.radians, CITIES[c])) for c in (a, b)]
    h = math.sin((lb - la) / 2) ** 2 + math.cos(la) * math.cos(lb) * math.sin((lp - lo) / 2) ** 2
    return 6371 * 2 * math.asin(math.sqrt(h))

def rank_ngos(needs, n_people, city, ngos):
    """ngos: dicts with id, name, city, stock{need: qty}, active, stock_age_h, expired_before."""
    out = []
    for g in ngos:
        covers = [n for n in needs if g["stock"].get(n, 0) >= n_people]
        if not covers: continue
        km = distance_km(city, g["city"])
        score = (0.45 * len(covers) / len(needs) + 0.30 * math.exp(-km / 300) + 0.15 / (1 + g["active"])
                 + 0.10 * (g["stock_age_h"] <= STALE_HOURS) - 0.30 * g["expired_before"])
        out.append({"ngo_id": g["id"], "name": g["name"], "covers": covers, "km": round(km), "score": round(score, 3)})
    return sorted(out, key=lambda x: -x["score"])
