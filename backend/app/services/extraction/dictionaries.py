"""Configurable dictionaries for Indian land-record terminology.

All dicts are loaded from Python here but are designed to be externalized
to JSON/YAML later via config. Hybrid approach: regex + rule + dict + light NLP.
"""

# Survey terminology variants (English + transliterated)
SURVEY_KEYWORDS = [
    "survey no", "survey number", "sy no", "s no", "s.no", "survey", "sy. no",
    "survey_no", "sarve no",  # common OCR error
    "survey no.", "survey number.", "surveyno",
]

KHATA_KEYWORDS = [
    "khata", "khatta", "khatha", "khata no", "khata number", "khatta no",
    "khata_no", "khata no.", "khata number.", "khatha no",
]

AREA_KEYWORDS = [
    "area", "extent", "measurement", "vistar", "kshetra",
    "total area", "land area", "area of land",
]

# Area units (Indian)
AREA_UNITS = {
    "acre": ["acre", "acres", "ac", "acr", "acres."],
    "gunta": ["gunta", "guntas", "guntas.", "gta", "gunta."],
    "hectare": ["hectare", "hectares", "hec", "ha", "hect."],
    "cent": ["cent", "cents", "cnt"],
    "sqft": ["sq ft", "sqft", "sq. ft", "sq ft.", "sq. ft."],
    "bigha": ["bigha", "bighas", "biga"],
    "guntha": ["guntha", "gunthas"],  # variant of gunta
    "are": ["are", "ares"],
}

# Normalize unit aliases to canonical
UNIT_ALIASES = {}
for canonical, aliases in AREA_UNITS.items():
    for a in aliases:
        UNIT_ALIASES[a.lower()] = canonical
    UNIT_ALIASES[canonical] = canonical

# Mutation terminology
MUTATION_KEYWORDS = [
    "mutation", "mutation no", "mutation number", "mutation_no",
    "khata transfer", "transfer no", "mutation no.", "mut no",
    "mr no", "m.r. no",
]

# Land type terminology
LAND_TYPES = [
    "agricultural", "non-agricultural", "na", "n.a", "commercial", "residential",
    "dry", "wet", "dry land", "wet land", "bagayath", "bagayat", "jirayat",
    "kharab", "pot kharab", "government", "forest", "barren",
]

# Regional / administrative
VILLAGE_KEYWORDS = ["village", "grama", "gram", "gaon", "village name", "grama:", "village:"]
TALUK_KEYWORDS = ["taluk", "taluka", "taluk:", "taluka:", "tahsil", "tehsil"]
DISTRICT_KEYWORDS = ["district", "district:", "dist:", "jilla", "zila"]
STATE_KEYWORDS = ["state", "state:", "rajya"]

# State names (partial, India)
STATE_NAMES = [
    "karnataka", "maharashtra", "tamil nadu", "tamilnadu", "telangana", "gujarat",
    "west bengal", "bengal", "kerala", "punjab", "haryana", "uttar pradesh", "bihar",
    "madhya pradesh", "rajasthan", "odisha", "assam", "andhra pradesh", "goa", "himachal pradesh",
    "karnataka:", "andhra:", "tamil nadu:", "kerala:",
]

# District names - generic, will be matched via pattern not exhaustive list
# Taluk/village are free-form, so dictionary is for validation, not exhaustive

# Owner title hints for name extraction (light NLP)
OWNER_TITLES = ["mr", "mrs", "sri", "smt", "shri", "shrimati", "s/o", "d/o", "w/o", "c/o"]

# Mutation date patterns are handled via regex, not dict

# Abbreviations
ABBREVIATIONS = {
    "sy": "survey",
    "kh": "khata",
    "dist": "district",
    "tal": "taluk",
    "vill": "village",
}

# Confidence weights per dictionary hit
DICT_CONFIDENCE = {
    "survey": 0.97,
    "khata": 0.97,
    "area": 0.88,
    "mutation": 0.90,
    "land_type": 0.85,
    "village": 0.80,
    "taluk": 0.80,
    "district": 0.80,
    "state": 0.85,
    "owner": 0.75,
}
