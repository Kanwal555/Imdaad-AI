from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
NEEDS = ["food", "water", "shelter", "clothing", "search_and_rescue", "medical_help", "medical_products"]
TOP_K = 3            # NGOs contacted per round
OFFER_MINUTES = 10   # no answer in this time -> agent moves on
STALE_HOURS = 24     # older stock is shown as "unconfirmed" and ranked lower
CITIES = {  # approximate coordinates, city level only
    "Karachi": (24.86, 67.00), "Hyderabad": (25.39, 68.37), "Sukkur": (27.71, 68.85), "Larkana": (27.56, 68.21),
    "Dadu": (26.73, 67.78), "Quetta": (30.18, 66.98), "Multan": (30.16, 71.52), "Dera Ghazi Khan": (30.05, 70.63),
    "Bahawalpur": (29.40, 71.68), "Faisalabad": (31.42, 73.08), "Lahore": (31.55, 74.34), "Sialkot": (32.49, 74.53),
    "Rawalpindi": (33.60, 73.04), "Islamabad": (33.68, 73.05), "Peshawar": (34.01, 71.58), "Nowshera": (34.01, 71.98),
    "Swat": (34.77, 72.36), "Muzaffarabad": (34.37, 73.47), "Gilgit": (35.92, 74.31),
}
