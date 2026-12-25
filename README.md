# Imdaad AI (prototype)

A person writes what they need. The AI agent works out the needs, finds NGOs with enough stock, and contacts them. The first NGO to accept gets the case, and the request closes for the others.

## Run
Needs Python 3.10 or newer, and internet for the first install.
- **Windows:** double-click `run.bat`
- **Mac/Linux:** `sh run.sh`

Then open http://localhost:8501. Stop with Ctrl+C.

## Demo
1. **Get help**: "Ghar doob gaya hai, hum 6 log hain. Khana aur peene ka pani chahiye", city Karachi. Note which NGOs were contacted.
2. In a second browser window: **NGO dashboard > My NGO**. Log in as a contacted NGO. The name, phone and address are not shown yet.
3. Press **Accept**. Contact details appear, stock goes down, and other NGOs lose the request.
4. Press **On the way**, then **Delivered**. The user's page updates by itself, and contact details are hidden again.

| City | Username | City | Username |
|---|---|---|---|
| Karachi | umeed | Multan | punjab |
| Hyderabad | sahara | Lahore | ravi |
| Sukkur | indus | Islamabad | margalla |
| Larkana | shifa | Peshawar | khyber |
| Dadu | mehran | Swat | swat |
| Quetta | bolan | Muzaffarabad | neelum |

Demo password for all: `demo123`. All NGOs are made up (`data/ngos.csv`).

## How it works
| File | Job |
|---|---|
| `train_model.py` | Trains TF-IDF + One-vs-Rest Logistic Regression |
| `backend/agent.py` | The agent: understand, plan, contact, watch, re-plan |
| `backend/ai.py` | Needs, urgency, duplicates, NGO ranking |
| `backend/privacy.py` | Removes personal details, encrypts contacts |
| `backend/main.py` | FastAPI backend |
| `backend/db.py` | SQLite database |
| `app.py` | Streamlit pages |

**Agent:** it is our own Python code, not a chatbot. It chooses NGOs, moves on after a rejection or 10 minutes without a reply, splits needs between NGOs, and retries when stock is updated. No Gemini or other outside AI service is used.

**Ranking:** needs covered 45%, distance 30%, workload 15%, fresh stock 10%.

**Privacy:** name, phone, address and the original message are encrypted in a separate table. The agent's database connection is blocked from that table. It reads only a cleaned message and the city. The key is in `secret.key`: never share or upload it.

**Dataset:** used for training only, never stored in the app database.

## Limits
- English test score: micro F1 0.72. Food and water are strong (0.83, 0.82). Rescue (0.44) and medical help (0.50) are weak, so clear keywords are used as a backup.
- Roman Urdu has a small hand-written training set and no large test set.
- Message cleaning uses rules and can miss unusual names or addresses inside the message.
- Not built yet: map, NGO sign-up, PostgreSQL, RabbitMQ, HTTPS. Do not use with real victims' data.

## Tests
`pip install pytest httpx` then `python -m pytest`

## Credit
Disaster Response Messages dataset by Robert Munro, CC BY 4.0, https://github.com/rmunro/disaster_response_messages. Changed: fewer columns, and messages marked as containing personal information removed.
