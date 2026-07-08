import pandas as pd
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from functools import partial

from syntax import REDS

def round_4(val):
    try:
        return f"{float(val):.4f}"
    except:
        return val

def update_coordinate(row, coord_map):
    key = str(row.get("POL + Certif", "")).strip()

    if key in coord_map:
        row["ORIGINAL_Y_COORDINATE"] = round_4(
            coord_map[key].get("ORIGINAL_Y_COORDINATE REV")
        )
        row["ORIGINAL_X_COORDINATE"] = round_4(
            coord_map[key].get("ORIGINAL_X_COORDINATE REV")
        )

    return row


def update_occ(row, occ_map, mapping_dict):
    key = str(row.get("POL + Certif", "")).strip()

    if key in occ_map:
        ojk = str(occ_map[key].get("OJK CODE", "")).strip()

        # ✅ CASE 1: OJK KOSONG → SET KOSONG
        if ojk == "" or ojk.lower() == "nan":
            row["OCCUPANCY_CODE"] = ""

        # ✅ CASE 2: ADA MAPPING
        elif ojk in mapping_dict:
            row["OCCUPANCY_CODE"] = mapping_dict[ojk]

        else:
            pass

    return row

def process_correction(input_sheet, correction_file):

    input_sheet = Path(input_sheet)
    correction_file = Path(correction_file)

    original = REDS.process(input_sheet)

    df_acc = original["df_acc"]
    df_head = original["df_head"].copy()
    df_pol = original["df_pol"].copy()
    df_polfin = original["df_polfin"]
    df_ri = original["df_ri"]
    df_risk = original["df_risk"].copy()
    df_riskfin = original["df_riskfin"].copy()
    df_secmod = original["df_secmod"]
    df_redsconj = original["df_redsconj"]

    pol_sheet = pd.read_excel(correction_file, sheet_name="pol", dtype=str)
    coord_sheet = pd.read_excel(correction_file, sheet_name="risk coordinate", dtype=str)
    occ_sheet = pd.read_excel(correction_file, sheet_name="occ code", dtype=str)
    risk_not_sheet = pd.read_excel(correction_file, sheet_name="pol risk not in riskfin", dtype=str)
    riskfin_not_sheet = pd.read_excel(correction_file, sheet_name="pol riskfin not in risk", dtype=str)
    mapping_sheet = pd.read_excel(input_sheet, sheet_name="Mapping")

    for df in [df_risk, coord_sheet, occ_sheet]:
        if "POL + Certif" in df.columns:
            df["POL + Certif"] = df["POL + Certif"].astype(str).str.strip()

    occ_sheet["OJK CODE"] = occ_sheet["OJK CODE"].astype(str).str.strip()
    mapping_sheet["OJK Code"] = mapping_sheet["OJK Code"].astype(str).str.strip()

    if not pol_sheet.empty:

        pol_sheet["POLICY_NUMBER"] = pol_sheet["POLICY_NUMBER"].astype(str).str.strip()
        pol_sheet["POLICYHOLDER_NAME"] = pol_sheet["POLICYHOLDER_NAME"].astype(str).str.strip()

        df_pol["POLICY_NUMBER"] = df_pol["POLICY_NUMBER"].astype(str).str.strip()
        df_pol["POLICYHOLDER_NAME"] = df_pol["POLICYHOLDER_NAME"].astype(str).str.strip()

        dup_pol = df_pol["POLICY_NUMBER"][df_pol["POLICY_NUMBER"].duplicated()].unique()

        valid_pairs = set(zip(
            pol_sheet["POLICY_NUMBER"],
            pol_sheet["POLICYHOLDER_NAME"]
        ))

        def keep_row(x):
            if x["POLICY_NUMBER"] in dup_pol:
                return (x["POLICY_NUMBER"], x["POLICYHOLDER_NAME"]) in valid_pairs
            return True  # keep all non-duplicate

        df_pol = df_pol[df_pol.apply(keep_row, axis=1)]


    coord_map = coord_sheet.set_index("POL + Certif").to_dict("index")
    occ_map = occ_sheet.set_index("POL + Certif").to_dict("index")
    mapping_dict = mapping_sheet.set_index("OJK Code")["NAICS Code"].astype(str).to_dict()

    rows = df_risk.to_dict("records")

    with ThreadPoolExecutor() as exe:
        rows = list(exe.map(partial(update_coordinate, coord_map=coord_map), rows))
        rows = list(exe.map(partial(update_occ, occ_map=occ_map, mapping_dict=mapping_dict), rows))

    df_risk = pd.DataFrame(rows)


    if "pol+seq" in df_riskfin.columns:
        delete_keys = set(riskfin_not_sheet["pol+seq"].astype(str))
        df_riskfin = df_riskfin[~df_riskfin["pol+seq"].astype(str).isin(delete_keys)]

    df_risk = df_risk.drop(columns=[c for c in ["pol+seq", "POL + Certif", "pol lookup"] if c in df_risk.columns])
    if "pol+seq" in df_riskfin.columns:
        df_riskfin = df_riskfin.drop(columns=["pol+seq"])

    df_head["NUMBER_OF_POL_RECORDS"] = len(df_pol)
    df_head["NUMBER_OF_POLFIN_RECORDS"] = len(df_polfin)
    df_head["NUMBER_OF_RISK_RECORDS"] = len(df_risk)
    df_head["NUMBER_OF_RISKFIN_RECORDS"] = len(df_riskfin)
    df_head["NUMBER_OF_ACC_RECORDS"] = len(df_acc)
    df_head["NUMBER_OF_RI_RECORDS"] = len(df_ri)
    df_head["NUMBER_OF_SECMOD_RECORDS"] = len(df_secmod)

    final_result = {
        "df_acc": df_acc,
        "df_head": df_head,
        "df_pol": df_pol,
        "df_polfin": df_polfin,
        "df_ri": df_ri,
        "df_risk": df_risk,
        "df_riskfin": df_riskfin,
        "df_secmod": df_secmod,
        "df_redsconj": df_redsconj,
    }

    path_df = pd.read_excel(input_sheet, sheet_name="Path", header=None).dropna(how="all")

    config = {str(r[0]).strip(): str(r[1]).strip() for _, r in path_df.iterrows()}
    output_path = Path(config["Output"])
    output_path.mkdir(parents=True, exist_ok=True)

    return final_result, output_path, correction_file.stem + "_final"


def write_txt_parallel(result_dict, output_folder):

    name_mapping = {
        "df_acc": "ID03_ACC",
        "df_head": "ID03_HEAD",
        "df_pol": "ID03_POL",
        "df_polfin": "ID03_POLFIN",
        "df_ri": "ID03_RI",
        "df_risk": "ID03_RISK",
        "df_riskfin": "ID03_RISKFIN",
        "df_secmod": "ID03_SECMOD",
    }

    def write_one(item):
        name, df = item

        if name not in name_mapping:
            return

        file_name = name_mapping[name]
        file_path = Path(output_folder) / f"{file_name}.txt"

        df.to_csv(file_path, sep="\t", index=False)

    with ThreadPoolExecutor() as exe:
        exe.map(write_one, result_dict.items())