"""Trains our own needs classifier: TF-IDF + One-vs-Rest Logistic Regression.
The dataset is only read here. It never goes into the app database."""
import json, itertools
import joblib, numpy as np, pandas as pd, sklearn
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import f1_score, precision_recall_fscore_support
from sklearn.multiclass import OneVsRestClassifier
from sklearn.pipeline import FeatureUnion, Pipeline
from backend.config import NEEDS, ROOT

# The dataset has no Roman Urdu, so we add a small hand-written set.
PHRASES = {
    "food": ["khana chahiye", "khane ko kuch nahi", "rashan khatam ho gaya", "bachay bhookay hain", "aata aur chawal chahiye", "roti nahi mili"],
    "water": ["peene ka pani nahi hai", "saaf pani chahiye", "pani khatam ho gaya peene ke liye", "hum pyasay hain", "peene ka paani bhej dein"],
    "shelter": ["ghar gir gaya", "ghar doob gaya rehne ki jagah nahi", "khaima chahiye", "tent chahiye", "khule asman ke neeche hain", "chhat gir gayi"],
    "clothing": ["kapray chahiye", "garam kapray nahi hain", "kambal chahiye", "sardi hai jackets chahiye", "kapde aur jootay chahiye"],
    "search_and_rescue": ["hum phans gaye hain", "malbay ke neeche dab gaye hain", "chhat par phansay hain kashti bhejein", "humein yahan se nikalo", "log pani mein beh gaye", "bachao rescue team bhejein"],
    "medical_help": ["doctor chahiye", "log zakhmi hain", "ammi bemar hain", "khoon beh raha hai", "ambulance bhejein", "bachay ko tez bukhar hai"],
    "medical_products": ["dawai chahiye", "dawaiyan khatam ho gayi", "insulin chahiye", "patti aur first aid chahiye", "ors aur medicine bhejein"],
}
NEUTRAL = ["selab ka pani sarak par aa gaya hai", "barish bohat tez ho rahi hai", "aj mausam kaisa hai", "shukriya aap ka",
           "bijli nahi hai", "raasta band hai", "zalzala aya tha hum theek hain", "sab khairiyat hai"]
PRE = ["", "assalam o alaikum ", "please ", "madad karein "]
POST = ["", " jaldi", " hum 6 log hain", " selab aya hai"]

def roman_urdu():
    rows = []
    def add(text, labels): rows.append((text, [int(n in labels) for n in NEEDS]))
    for n, ps in PHRASES.items():
        for a, p, z in itertools.product(PRE, ps, POST): add(a + p + z, {n})
    for a, b in itertools.combinations(NEEDS, 2):
        for p, q in itertools.product(PHRASES[a], PHRASES[b]): add(f"{p} aur {q}", {a, b})
    for a, p, z in itertools.product(PRE, NEUTRAL, POST): add(a + p + z, set())
    return [r[0] for r in rows], np.array([r[1] for r in rows])

def main():
    df = pd.read_csv(ROOT / "data/disaster_messages.csv.gz")
    part = {s: df[df.split == s] for s in df.split.unique()}
    tr, va, te = part["train"], part["validation"], part["test"]
    ux, uy = roman_urdu()
    X = list(tr.message) + ux
    Y = np.vstack([tr[NEEDS].values, uy])
    model = Pipeline([
        ("tfidf", FeatureUnion([
            ("word", TfidfVectorizer(ngram_range=(1, 2), min_df=3, sublinear_tf=True, strip_accents="unicode")),
            ("char", TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 4), min_df=5, max_features=40000, sublinear_tf=True))])),
        ("clf", OneVsRestClassifier(LogisticRegression(C=4, class_weight="balanced", solver="liblinear")))])
    model.fit(X, Y)
    pv = model.predict_proba(va.message)     # thresholds: validation split only
    grid = np.arange(0.2, 0.91, 0.05)
    th = [float(max(grid, key=lambda t: f1_score(va[n], pv[:, i] >= t, zero_division=0))) for i, n in enumerate(NEEDS)]
    pred = (model.predict_proba(te.message) >= np.array(th)).astype(int)   # scores: untouched test split
    p, r, f, s = precision_recall_fscore_support(te[NEEDS].values, pred, zero_division=0)
    metrics = {"test_messages": len(te), "train_messages": len(tr), "roman_urdu_examples_added": len(ux),
               "micro_f1": round(float(f1_score(te[NEEDS].values, pred, average="micro")), 3),
               "macro_f1": round(float(f.mean()), 3),
               "per_need": {n: {"precision": round(float(p[i]), 2), "recall": round(float(r[i]), 2), "f1": round(float(f[i]), 2), "support": int(s[i])} for i, n in enumerate(NEEDS)}}
    (ROOT / "model").mkdir(exist_ok=True)
    joblib.dump({"model": model, "thresholds": th, "sklearn": sklearn.__version__}, ROOT / "model/needs.pkl", compress=3)
    (ROOT / "model/metrics.json").write_text(json.dumps(metrics, indent=2))
    print(json.dumps(metrics, indent=2))

if __name__ == "__main__":
    main()
