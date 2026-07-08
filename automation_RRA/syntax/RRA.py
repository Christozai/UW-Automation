import pandas as pd
import numpy as np
from concurrent.futures import ThreadPoolExecutor, as_completed
import multiprocessing


def read_data(file_path_data, file_path_input):
    """Membaca semua data yang diperlukan"""
    data = pd.read_excel(file_path_data, sheet_name='sheet1', engine='openpyxl')
    previous = pd.read_excel(file_path_input, sheet_name='Previous', engine='openpyxl')
    RCSA = pd.read_excel(file_path_input, sheet_name='RCSA', engine='openpyxl')
    mapping_ojk_naics = pd.read_excel(file_path_input, sheet_name='Mapping OJK NAICS Code', engine='openpyxl')
    
    # Rename kolom previous
    previous = previous.rename(columns={'NoPolis': 'New Policy No.Check'})
    
    return data, previous, RCSA, mapping_ojk_naics


def process_final_data(data, previous, input_year, mapping_ojk_naics, RCSA):
    import re
    import pandas as pd
    import numpy as np

    # =====================
    # MERGE & BASIC
    # =====================
    final = pd.merge(data, previous, on='ANO', how='left')

    cols = final.columns.tolist()
    cols.insert(2, cols.pop(cols.index('New Policy No.Check')))
    final = final[cols]

    new_norm = final['NoPolis'].astype(str).str.strip()
    old_norm = final['New Policy No.Check'].astype(str).str.strip()

    final["Policy Status"] = np.where(
        old_norm.isna() | (old_norm == "nan") | (old_norm == ""),
        "New",
        np.where(new_norm.eq(old_norm), "Not new", "New")
    )

    cols = final.columns.tolist()
    cols.insert(3, cols.pop(cols.index("Policy Status")))
    final = final[cols]

    # =====================
    # EXTRA COLUMN
    # =====================
    final['TSI ZAI'] = final['AMOUNT TSI SHARE ADIRA']
    final['TSI Z'] = np.nan
    final['TZI IPZ'] = np.nan
    final['TREATY ZAI'] = final['QUOTASHARE-AMOUNT']
    final['TREATY Z'] = np.nan
    final['TREATY IPZ'] = np.nan
    final['BPPDAN AMOUNT'] = final['COMPULSORY-AMOUNT']

    # RB/RC
    final['RB/RC'] = np.where(
        final['TOC'].astype(str).str.contains(r'001|002|003|004|005|006|007|008|009',
        regex=True, na=False),
        'RB', 'RC'
    )

    # =====================
    # NAICS
    # =====================
    mapping_ojk_naics['OJK Code'] = mapping_ojk_naics['OJK Code'].str.replace(r'\s*\([^)]+\)', '', regex=True)
    mapping_ojk_naics['NAICS Code'] = mapping_ojk_naics['NAICS Code'].str.replace(r'\s*\([^)]+\)', '', regex=True)
    final['OKUPASI_CODE'] = final['OKUPASI_CODE'].str.replace(r'\s*\([^)]+\)', '', regex=True)

    mapping = dict(zip(mapping_ojk_naics["OJK Code"], mapping_ojk_naics["NAICS Code"]))
    final["NAICS Code"] = final["OKUPASI_CODE"].map(mapping)

    # =====================
    # YEAR
    # =====================
    col_name = f"Year {input_year}/Other Than {input_year}"
    final[col_name] = np.where(
        pd.to_datetime(final["StartDate"], errors="coerce").dt.year == int(input_year),
        str(input_year),
        f"Other than {input_year}"
    )

    # =====================
    # SHARIA
    # =====================
    final["Sharia/Conven"] = np.where(
        final["TOC"].astype(str).str.contains(r"Sharia|Syariah", case=False, regex=True, na=False),
        "Sharia", "Conven"
    )

    # =====================
    # KEYWORDS
    # =====================
    STOPWORDS = {
        "jl","jalan","rt","rw","no","blok","kec","kel",
        "kab","prov","indonesia","lantai","unit","floor","lt"
    }

    # ✅ tambahan khusus perumahan
    PERUM_STOP = {"perumahan", "perum", "perumn"}

    BUILDING_KEYWORDS = {
        "mall","plaza","square","center","centre","shopping","supermall","hypermall",
        "trade mall","city mall","emporium","avenue","shopping center","shopping mall",
        "city square","town square","district","junction","park","lifestyle park","grosir",
        "pasar","market","mart","village","complex",
        "apartment","apartemen","residence","residences","condominium","condo","tower",
        "suite","serviced apartment","soho","flat","rusun","rumah susun","mansion","garden",
        "hotel","resort","spa","villa","retreat","inn","guest house","hostel",
        "office","office tower","building","gedung","wisma","graha","corporate","financial tower",
        "airport","bandara","terminal",
        "warehouse","industrial","factory","plant","pergudangan","logistic",
        "department store","dept store","supermarket","store","butik",
        "convention","convention center","exhibition","hall","super block"
    }

    # =====================
    # NAME CONTAIN & CLEAR NAME
    # =====================
    def contains_building_keyword(text):
        if pd.isna(text):
            return ""
        text_lower = str(text).lower()
        return text if any(kw in text_lower for kw in BUILDING_KEYWORDS) else ""

    def extract_clear_name(text):
        if text == "" or pd.isna(text):
            return ""

        text = str(text).lower()

        # potong sebelum jl
        text = re.split(r'\b(jl|jalan)\b', text)[0]

        words = text.split()
        clean = []

        for w in words:
            # ✅ STOP kalau ketemu perumahan
            if w in PERUM_STOP:
                return ""
            if w in STOPWORDS:
                break
            clean.append(w)

        return " ".join(clean)

    print("Processing Name Contain & Clear Name...")
    final["Name_Contain"] = final["LocationOfRisk"].apply(contains_building_keyword)
    final["Clear_Name"] = final["Name_Contain"].apply(extract_clear_name)

    # =====================
    # MATCH BUILDING (LOGIC TETAP ✅)
    # =====================
    def tokenize(text):
        if pd.isna(text) or text == "":
            return set()
        text = str(text).lower()
        text = re.sub(r'[^a-z0-9\s]', ' ', text)
        return set(text.split())

    rcsa_desc = RCSA['DESCRIPTION'].fillna("").astype(str)
    rcsa_coord = RCSA['RISK COORDINATE']

    rcsa_tokens = [tokenize(x) for x in rcsa_desc]

    def match_building_strict(clear_name):

        if pd.isna(clear_name) or clear_name == "":
            return ""

        clear_tokens = tokenize(clear_name)

        if len(clear_tokens) < 2:
            return ""

        GENERIC = {
            "mall","plaza","city","square","center","centre",
            "shopping","building","tower","residence"
        }

        best_match = ""
        best_score = 0
        best_specific = 0

        for desc, desc_tokens in zip(rcsa_desc, rcsa_tokens):

            if not desc_tokens.issubset(clear_tokens):
                continue

            non_generic = {t for t in desc_tokens if t not in GENERIC}

            if len(non_generic) == 0:
                continue

            score = len(desc_tokens)
            specificity = len(non_generic)

            if (
                score > best_score or
                (score == best_score and specificity > best_specific)
            ):
                best_score = score
                best_specific = specificity
                best_match = desc

        return best_match

    print("Processing Building Mapping...")
    final["Building_Name"] = final["Clear_Name"].apply(match_building_strict)

    # =====================
    # FIX ORDER
    # =====================
    cols = final.columns.tolist()
    cols.remove("Name_Contain")
    cols.remove("Clear_Name")

    idx = cols.index("Building_Name")
    cols = cols[:idx] + ["Name_Contain", "Clear_Name"] + cols[idx:]

    final = final[cols]

    # =====================
    # COORDINATE ✅ SAFEGUARD
    # =====================
    rcsa_map = dict(zip(rcsa_desc, rcsa_coord))

    final['Building_Coordinate'] = final['Building_Name'].apply(
        lambda x: rcsa_map[x] if x != "" and x in rcsa_map else ""
    )

    # =====================
    # COMPARE
    # =====================
    def compare_coord(row):
        if row['Building_Name'] == "":
            return ""

        b = str(row['Building_Coordinate']).replace(" ", "")
        r = str(row['RISK COORDINATE DESCRIPTION']).replace(" ", "")

        if b == "":
            return ""

        return "yes" if b == r else "no"

    final['compare with risk coordinate'] = final.apply(compare_coord, axis=1)

    return final, col_name


def add_rcsa_classification(rc, RCSA):
    """Tambahkan kolom RCSA/NON-RCSA pada data RC"""
    rc_key = rc["RISK COORDINATE DESCRIPTION"].astype(str).str.strip()
    rcsa_key = RCSA["RISK COORDINATE"].astype(str).str.strip()
    
    rc_key_norm = rc_key.str.replace(r'\s+','',regex = True)
    rcsa_key_norm = rcsa_key.str.replace(r'\s+','',regex = True)
    
    rcsa_set = set(rcsa_key_norm.dropna())

    is_rcsa = rc_key_norm.isin(rcsa_set)
    rc.insert(
        17,
        "RCSA/NON-RCSA",
        is_rcsa.map({True: "RCSA", False: "NON-RCSA"})
    )
    return rc


def create_summary_table(df, column_list, group_col, num_cols):
    """Membuat summary table dengan Grand Total"""
    result = (
        df[column_list]
        .groupby(group_col, as_index=False)
        .sum()
    )
    
    result[num_cols] = result[num_cols].apply(pd.to_numeric, errors="coerce")
    totals = result[num_cols].sum(numeric_only=True)
    
    grand_total_row = pd.DataFrame([{
        group_col: "Grand Total",
        "TREATY ZAI": totals["TREATY ZAI"],
        "SURPLUS 1-AMOUNT": totals["SURPLUS 1-AMOUNT"],
    }])
    
    result = pd.concat([result, grand_total_row], ignore_index=True)
    return result


def process_rc_category(rc, col_name, input_year, rcsa_status, year_filter, sharia_conven):
    """Process satu kategori RC"""
    column = ['RISK COORDINATE DESCRIPTION', 'TREATY ZAI', 'SURPLUS 1-AMOUNT']
    num_cols = ["TREATY ZAI", "SURPLUS 1-AMOUNT"]
    
    filtered = rc[
        (rc['RCSA/NON-RCSA'] == rcsa_status) &
        (rc[col_name].astype(str) == year_filter) &
        (rc['Sharia/Conven'] == sharia_conven)
    ]
    
    return create_summary_table(filtered, column, 'RISK COORDINATE DESCRIPTION', num_cols)


def process_rb_category(rb, col_name, year_filter, sharia_conven):
    """Process satu kategori RB"""
    column_rb = ['DESCRIPTION', 'TREATY ZAI', 'SURPLUS 1-AMOUNT']
    num_cols = ["TREATY ZAI", "SURPLUS 1-AMOUNT"]
    
    filtered = rb[
        (rb[col_name].astype(str) == year_filter) &
        (rb['Sharia/Conven'] == sharia_conven)
    ]
    
    return create_summary_table(filtered, column_rb, 'DESCRIPTION', num_cols)


def generate_all_tables(final, RCSA, input_year, col_name, max_workers=None):

    if max_workers is None:
        max_workers = max(2, multiprocessing.cpu_count() - 1)

    rc = final[final["RB/RC"].str.upper().eq("RC")].copy()
    rc = add_rcsa_classification(rc, RCSA)

    rb = final[final["RB/RC"].str.upper().eq("RB")].copy()

    rc_tasks = [
        (f"RCSA {input_year} Conven", process_rc_category, rc, col_name, input_year, "RCSA", str(input_year), "Conven"),
        (f"NON-RCSA {input_year} Conven", process_rc_category, rc, col_name, input_year, "NON-RCSA", str(input_year), "Conven"),
        (f"RCSA {input_year} Sharia", process_rc_category, rc, col_name, input_year, "RCSA", str(input_year), "Sharia"),
        (f"NON-RCSA {input_year} Sharia", process_rc_category, rc, col_name, input_year, "NON-RCSA", str(input_year), "Sharia"),
        (f"RCSA Other than {input_year} Conven", process_rc_category, rc, col_name, input_year, "RCSA", f"Other than {input_year}", "Conven"),
        (f"NON-RCSA Other than {input_year} Conven", process_rc_category, rc, col_name, input_year, "NON-RCSA", f"Other than {input_year}", "Conven"),
        (f"RCSA Other than {input_year} Sharia", process_rc_category, rc, col_name, input_year, "RCSA", f"Other than {input_year}", "Sharia"),
        (f"NON-RCSA Other than {input_year} Sharia", process_rc_category, rc, col_name, input_year, "NON-RCSA", f"Other than {input_year}", "Sharia"),
    ]

    rb_tasks = [
        (f"Conven {input_year}", process_rb_category, rb, col_name, str(input_year), "Conven"),
        (f"Sharia {input_year}", process_rb_category, rb, col_name, str(input_year), "Sharia"),
        (f"Conven Other than {input_year}", process_rb_category, rb, col_name, f"Other than {input_year}", "Conven"),
        (f"Sharia Other than {input_year}", process_rb_category, rb, col_name, f"Other than {input_year}", "Sharia"),
    ]

    results = {}
    future_to_name = {}

    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        for name, func, *args in rc_tasks + rb_tasks:
            future = executor.submit(func, *args)
            future_to_name[future] = name

        for future in as_completed(future_to_name):
            sheet_name = future_to_name[future]
            results[sheet_name] = future.result()

    results["Data"] = final
    results["RC"] = rc
    results["RB"] = rb

    return results
