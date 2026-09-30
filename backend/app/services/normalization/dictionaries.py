"""Configurable dictionaries for normalization.

Each normalization rule is documented as RULE_NAME -> description.
"""

# Area unit canonical mapping (lowercase key -> canonical)
AREA_UNIT_NORMALIZATION = {
    # Acre variants
    "acre": "acre",
    "acres": "acre",
    "ac": "acre",
    "a": "acre",  # Careful: 'a' could be ambiguous, but in area context it's acre
    "ac.": "acre",
    "acre.": "acre",
    "acres.": "acre",
    # Gunta
    "gunta": "gunta",
    "guntas": "gunta",
    "gta": "gunta",
    "gunta.": "gunta",
    "guntha": "gunta",
    "gunthas": "gunta",
    # Hectare
    "hectare": "hectare",
    "hectares": "hectare",
    "hec": "hectare",
    "ha": "hectare",
    "hec.": "hectare",
    "hectare.": "hectare",
    # Cent
    "cent": "cent",
    "cents": "cent",
    "cnt": "cent",
    # Sq ft
    "sq ft": "sq ft",
    "sqft": "sq ft",
    "sq. ft": "sq ft",
    "sq ft.": "sq ft",
    "sq. ft.": "sq ft",
    "sq. ft": "sq ft",
    # Bigha
    "bigha": "bigha",
    "bighas": "bigha",
    "biga": "bigha",
    # Are
    "are": "are",
    "ares": "are",
}

# Area unit normalization rules (for traceability)
AREA_UNIT_RULES = {
    "acre": "AREA_UNIT_ACRE_TO_ACRE",
    "acres": "AREA_UNIT_ACRES_TO_ACRE",
    "ac": "AREA_UNIT_AC_TO_ACRE",
    "a": "AREA_UNIT_A_TO_ACRE",
    "ac.": "AREA_UNIT_AC_DOT_TO_ACRE",
    "gunta": "AREA_UNIT_GUNTA_TO_GUNTA",
    "guntas": "AREA_UNIT_GUNTAS_TO_GUNTA",
    "gta": "AREA_UNIT_GTA_TO_GUNTA",
    "hectare": "AREA_UNIT_HECTARE_TO_HECTARE",
    "hectares": "AREA_UNIT_HECTARES_TO_HECTARE",
    "ha": "AREA_UNIT_HA_TO_HECTARE",
    "cent": "AREA_UNIT_CENT_TO_CENT",
    "cents": "AREA_UNIT_CENTS_TO_CENT",
    "sq ft": "AREA_UNIT_SQFT_TO_SQ_FT",
    "sqft": "AREA_UNIT_SQFT_TO_SQ_FT",
    "bigha": "AREA_UNIT_BIGHA_TO_BIGHA",
}

# Survey / Khata normalization rules
SURVEY_RULES = {
    "TRIM": "SURVEY_TRIM",
    "UPPER": "SURVEY_UPPER",
    "SLASH_NORMALIZE": "SURVEY_SLASH_NORMALIZE",
    "REMOVE_DOUBLE_SLASH": "SURVEY_REMOVE_DOUBLE_SLASH",
    "SPACE_NORMALIZE": "SURVEY_SPACE_NORMALIZE",
}

# Owner name rules
OWNER_RULES = {
    "TRIM": "OWNER_TRIM",
    "TITLECASE": "OWNER_TITLECASE",
    "EXTRA_SPACE": "OWNER_EXTRA_SPACE",
    "UPPER_TO_TITLE": "OWNER_UPPER_TO_TITLE",
}

# Place name rules (village, taluk, district)
PLACE_RULES = {
    "TRIM": "PLACE_TRIM",
    "TITLECASE": "PLACE_TITLECASE",
    "ABBR_EXPAND": "PLACE_ABBR_EXPAND",
    "PUNCTUATION": "PLACE_PUNCTUATION",
}

# Place abbreviations to expand
PLACE_ABBR = {
    "vill.": "Village",
    "vill": "Village",
    "dist.": "District",
    "dist": "District",
    "tal.": "Taluk",
    "tal": "Taluk",
    "tq.": "Taluk",
    "tq": "Taluk",
    "gr.": "Grama",
    "gr": "Grama",
}

# Mutation rules
MUTATION_RULES = {
    "UPPER": "MUTATION_UPPER",
    "SLASH_NORMALIZE": "MUTATION_SLASH_NORMALIZE",
    "TRIM": "MUTATION_TRIM",
}

# Date normalization: various input -> DD/MM/YYYY
DATE_INPUT_FORMATS = [
    "%d/%m/%Y",
    "%d-%m-%Y",
    "%d.%m.%Y",
    "%Y-%m-%d",
    "%Y/%m/%d",
    "%d/%m/%y",
    "%d-%m-%y",
]
DATE_OUTPUT_FORMAT = "%d/%m/%Y"
DATE_RULES = {
    "SLASH": "MUTATION_DATE_SLASH_NORMALIZE",
    "ISO_TO_DMY": "MUTATION_DATE_ISO_TO_DMY",
}
