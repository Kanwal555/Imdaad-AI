"""Privacy gate: the AI only ever receives the output of redact()."""
import os, re
from cryptography.fernet import Fernet
from .config import ROOT

def _fernet():
    path = ROOT / "secret.key"
    key = os.getenv("IMDAAD_KEY")
    if not key:
        if not path.exists(): path.write_bytes(Fernet.generate_key())
        key = path.read_bytes()
    return Fernet(key)

def encrypt(text): return _fernet().encrypt(text.encode()).decode()
def decrypt(token): return _fernet().decrypt(token.encode()).decode()

PATTERNS = [
    (r"[\w.+-]+@[\w-]+\.[\w.]+", "[email]"),
    (r"\+?\d(?:[\s-]?\d){8,}", "[number]"),       # phone numbers and CNIC
    (r"(?i)\b(my name is|mera naam|i am called)\s+\w+", r"\1 [name]"),
    (r"(?i)\b(house|makaan|makan|street|gali|flat|plot)\s*(no\.?|number|#)?\s*\d+\w*", "[address]"),
]
def redact(text, name="", address=""):
    if address.strip(): text = re.sub(re.escape(address.strip()), "[address]", text, flags=re.I)
    for word in name.split():
        if len(word) > 2: text = re.sub(rf"\b{re.escape(word)}\b", "[name]", text, flags=re.I)
    for pat, rep in PATTERNS: text = re.sub(pat, rep, text)
    return text
