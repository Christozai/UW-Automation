import os
import zipfile
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed

import numpy as np
import pandas as pd


REQUIRED_REDS_KEYS = [
    "ID03_ACC",
    "ID03_HEAD",
    "ID03_POL",
    "ID03_POLFIN",
    "ID03_RI",
    "ID03_RISK",
    "ID03_RISKFIN",
    "ID03_SECMOD",
    "RedsConjuntion",
]


def _clean_path_value(value):
    if pd.isna(value):
        return ""
    return str(value).replace("\r", "").replace("\n", "").strip()


def read_path_config(input_path):
    path_df = pd.read_excel(
        input_path,
        sheet_name="Path",
        engine="openpyxl",
        header=None,
        dtype=str,
    )
    path_df = path_df.dropna(how="all")

    config = {}
    for _, row in path_df.iterrows():
        key = _clean_path_value(row.iloc[0]) if len(row) > 0 else ""
        value = _clean_path_value(row.iloc[1]) if len(row) > 1 else ""
        if key:
            config[key] = value

    folder_reds = config.get("Folder REDS", "")
    output_path = config.get("Output", "")

    if not folder_reds:
        raise ValueError("Path 'Folder REDS' tidak ditemukan / kosong di sheet Path.")
    if not output_path:
        raise ValueError("Path 'Output' tidak ditemukan / kosong di sheet Path.")

    return Path(folder_reds), Path(output_path)


def read_reference_sheets(input_path, max_workers=None):
    sheets = {
        "mapping": "Mapping",
        "Naics": "NAICS Code",
        "id03_prev": "ID03_Risk Previous",
    }

    def _read(item):
        var_name, sheet_name = item
        df = pd.read_excel(input_path, sheet_name=sheet_name, engine="openpyxl")
        return var_name, df

    results = {}
    workers = max_workers or min(len(sheets), (os.cpu_count() or 4))
    with ThreadPoolExecutor(max_workers=workers) as executor:
        future_map = {executor.submit(_read, item): item for item in sheets.items()}
        for future in as_completed(future_map):
            var_name, df = future.result()
            results[var_name] = df

    return results["mapping"], results["Naics"], results["id03_prev"]


def _read_one_zip(zip_path):
    base_name = zip_path.stem
    with zipfile.ZipFile(zip_path, "r") as z:
        members = z.namelist()
        if base_name == "RedsConjuntion":
            xlsx_members = [m for m in members if m.lower().endswith(".xlsx")]
            if not xlsx_members:
                print(f"TIDAK ketemu xlsx utk {base_name} di {zip_path.name}")
                return base_name, None
            target = xlsx_members[0]
            print(f"Membaca (XLSX): {zip_path.name} -> {target}")
            with z.open(target) as f:
                df = pd.read_excel(f, dtype=str)
            return base_name, df

        txt_members = [
            m for m in members
            if m.lower().endswith(".txt") and base_name.lower() in m.lower()
        ]
        if not txt_members:
            print(f"TIDAK ketemu txt utk {base_name} di {zip_path.name}")
            return base_name, None
        target = txt_members[0]
        print(f"Membaca (TXT): {zip_path.name} -> {target}")
        with z.open(target) as f:
            df = pd.read_csv(
                f,
                sep="\t",
                encoding="utf-8",
                dtype=str,
                low_memory=False,
                keep_default_na=False,
            )
        return base_name, df


def load_reds_files(folder_reds, max_workers=None):
    folder_zip = Path(folder_reds)
    if not folder_zip.exists():
        raise FileNotFoundError(f"Folder REDS tidak ditemukan: {folder_zip}")

    zip_paths = sorted(folder_zip.glob("*.zip"))
    if not zip_paths:
        raise FileNotFoundError(f"Tidak ada file .zip di folder REDS: {folder_zip}")

    dfs = {}
    workers = max_workers or min(len(zip_paths), (os.cpu_count() or 4) * 2)
    with ThreadPoolExecutor(max_workers=workers) as executor:
        future_map = {executor.submit(_read_one_zip, zip_path): zip_path for zip_path in zip_paths}
        for future in as_completed(future_map):
            base_name, df = future.result()
            if df is not None:
                dfs[base_name] = df

    missing = [key for key in REQUIRED_REDS_KEYS if key not in dfs]
    if missing:
        raise KeyError("File REDS berikut belum berhasil dibaca: " + ", ".join(missing))

    return dfs


def process(input_path, max_workers=None):
    input_path = Path(input_path)
    folder_reds, output_path = read_path_config(input_path)
    mapping, Naics, id03_prev = read_reference_sheets(input_path, max_workers=max_workers)
    dfs = load_reds_files(folder_reds, max_workers=max_workers)

    df_acc    = dfs["ID03_ACC"]
    df_head   = dfs["ID03_HEAD"]
    df_pol    = dfs["ID03_POL"]
    df_polfin = dfs["ID03_POLFIN"]
    df_ri     = dfs["ID03_RI"]
    df_risk   = dfs["ID03_RISK"]
    df_riskfin= dfs["ID03_RISKFIN"]
    df_secmod = dfs["ID03_SECMOD"]
    df_redsconj = dfs['RedsConjuntion']
    duplicate_keys = (
        df_pol["POLICY_NUMBER"]
        .value_counts()
        .loc[lambda s: s > 1]
        .index
    )
    df_pol_dup = df_pol[df_pol["POLICY_NUMBER"].isin(duplicate_keys)].copy()
    df_pol_dup = df_pol_dup.sort_values(["POLICY_NUMBER"]).reset_index(drop=True)
    print("Jumlah row pol double:", len(df_pol_dup))
    df_risk.columns = df_risk.columns.str.strip()
    id03_prev.columns = id03_prev.columns.str.strip()
    df_risk["NUMBER_OF_STORIES"] = df_risk["NUMBER_OF_STORIES"].replace(
        ["0", 0, "0.0", 0.0],
        "1"
    )
    street_nan = df_risk[
        df_risk["STREET"].astype(str).str.strip().eq("")
    ].copy()
    pol_certif = (
        df_risk["POLICY_NUMBER"].astype(str).str.strip()
        + "-"
        + df_risk["LOCATION_NUMBER"].astype(str).str.strip()
    )
    if "POL + Certif" not in df_risk.columns:
        pol_certif = (
            df_risk["POLICY_NUMBER"].astype(str).str.strip()
            + "-"
            + df_risk["LOCATION_NUMBER"].astype(str).str.strip()
        )
        df_risk.insert(2, "POL + Certif", pol_certif)
    lookup_y = (
        id03_prev
        .dropna(subset=["POL + CERTI"])
        .drop_duplicates(subset=["POL + CERTI"], keep="first")
        .set_index("POL + CERTI")["ORIGINAL_Y_COORDINATE REV"]
    )
    mask_y_kosong = (
        df_risk["ORIGINAL_Y_COORDINATE"].isna()
        | df_risk["ORIGINAL_Y_COORDINATE"].astype(str).str.strip().eq("")
    )
    nilai_pengganti_y = df_risk.loc[mask_y_kosong, "POL + Certif"].map(lookup_y)
    mask_ada_pengganti_y = nilai_pengganti_y.notna() & nilai_pengganti_y.astype(str).str.strip().ne("")
    df_risk.loc[nilai_pengganti_y[mask_ada_pengganti_y].index,
        "ORIGINAL_Y_COORDINATE"
    ] = nilai_pengganti_y[mask_ada_pengganti_y]

    lookup_x = (
        id03_prev
        .dropna(subset=["POL + CERTI"])
        .drop_duplicates(subset=["POL + CERTI"], keep="first")
        .set_index("POL + CERTI")["ORIGINAL_X_COORDINATE REV"]
    )
    mask_X_kosong = (
        df_risk["ORIGINAL_X_COORDINATE"].isna()
        | df_risk["ORIGINAL_X_COORDINATE"].astype(str).str.strip().eq("")
    )
    nilai_pengganti_x = df_risk.loc[mask_X_kosong, "POL + Certif"].map(lookup_x)
    mask_ada_pengganti_x = nilai_pengganti_x.notna() & nilai_pengganti_x.astype(str).str.strip().ne("")
    df_risk.loc[nilai_pengganti_x[mask_ada_pengganti_x].index,
        "ORIGINAL_X_COORDINATE"
    ] = nilai_pengganti_x[mask_ada_pengganti_x]
    df_redsconj.columns = df_redsconj.columns.str.strip()
    for col in ["certificateno_EQ", "CertificateConjuntNo"]:
        df_redsconj[col] = df_redsconj[col].fillna("000000")        # NaN asli -> "000000"
        df_redsconj[col] = df_redsconj[col].astype(str).str.strip() # jadikan string & strip
        df_redsconj[col] = df_redsconj[col].replace(
            {"nan": "000000", "NaN": "000000", "None": "000000", "<NA>": "000000", "": "000000"}
        )
    for col in ["PolicyNo_EQ", "PolicyNoNonEQ"]:
        df_redsconj[col] = df_redsconj[col].fillna("")
        df_redsconj[col] = df_redsconj[col].astype(str).str.strip()
        df_redsconj[col] = df_redsconj[col].replace(
            {"nan": "", "NaN": "", "None": "", "<NA>": ""}
        )
    for col in ["Pol EQ", "Pol PAR"]:
        if col in df_redsconj.columns:
            df_redsconj = df_redsconj.drop(columns=[col])
    df_redsconj["Pol EQ"]  = df_redsconj["PolicyNo_EQ"]   + "-" + df_redsconj["certificateno_EQ"]
    df_redsconj["Pol PAR"] = df_redsconj["PolicyNoNonEQ"] + "-" + df_redsconj["CertificateConjuntNo"]
    cols = list(df_redsconj.columns)
    df_risk.columns = df_risk.columns.str.strip()
    df_redsconj.columns = df_redsconj.columns.str.strip()
    df_risk["POL + Certif"] = df_risk["POL + Certif"].astype(str).str.strip()
    df_redsconj["Pol EQ"]   = df_redsconj["Pol EQ"].astype(str).str.strip()
    df_redsconj["Pol PAR"]  = df_redsconj["Pol PAR"].astype(str).str.strip()
    mask_y_kosong = (
        df_risk["ORIGINAL_Y_COORDINATE"].isna()
        | df_risk["ORIGINAL_Y_COORDINATE"].astype(str).str.strip().eq("")
    )
    lookup_pol_par = (
        df_redsconj
        .dropna(subset=["Pol EQ"])
        .drop_duplicates(subset=["Pol EQ"], keep="first")
        .set_index("Pol EQ")["Pol PAR"]
    )
    pol_lookup = pd.Series("", index=df_risk.index, dtype="object")
    pol_lookup.loc[mask_y_kosong] = (
        df_risk.loc[mask_y_kosong, "POL + Certif"].map(lookup_pol_par)
    )
    if "pol lookup" in df_risk.columns:
        df_risk = df_risk.drop(columns=["pol lookup"])
    df_risk.insert(3, "pol lookup", pol_lookup)

    df_risk.columns = df_risk.columns.str.strip()
    df_risk["POL + Certif"] = (
        df_risk["POL + Certif"]
        .astype(str)
        .str.strip()
        .replace({"nan": "", "NaN": "", "None": "", "<NA>": ""})
    )
    df_risk["pol lookup"] = (
        df_risk["pol lookup"]
        .astype(str)
        .str.strip()
        .replace({"nan": "", "NaN": "", "None": "", "<NA>": ""})
    )
    df_risk["ORIGINAL_Y_COORDINATE"] = (
        df_risk["ORIGINAL_Y_COORDINATE"]
        .astype(str)
        .str.strip()
        .replace({"nan": "", "NaN": "", "None": "", "<NA>": ""})
    )
    lookup_y_from_pol_certif = (
        df_risk[
            (df_risk["POL + Certif"] != "") &
            (df_risk["ORIGINAL_Y_COORDINATE"] != "")
        ]
        .drop_duplicates(subset=["POL + Certif"], keep="first")
        .set_index("POL + Certif")["ORIGINAL_Y_COORDINATE"]
    )
    mask_y_kosong = df_risk["ORIGINAL_Y_COORDINATE"].eq("")
    mask_pol_lookup_ada = df_risk["pol lookup"].ne("")
    nilai_y_dari_pol_lookup = df_risk.loc[
        mask_y_kosong & mask_pol_lookup_ada,
        "pol lookup"
    ].map(lookup_y_from_pol_certif)
    mask_ada_hasil = nilai_y_dari_pol_lookup.notna() & nilai_y_dari_pol_lookup.astype(str).str.strip().ne("")
    df_risk.loc[
        nilai_y_dari_pol_lookup[mask_ada_hasil].index,
        "ORIGINAL_Y_COORDINATE"
    ] = nilai_y_dari_pol_lookup[mask_ada_hasil]

    def clean_text(s):
        return (
            s.astype("string")
             .fillna("")
             .str.strip()
             .replace({"nan": "", "NaN": "", "None": "", "<NA>": ""})
        )
    df_risk["POL + Certif"] = clean_text(df_risk["POL + Certif"])
    df_risk["pol lookup"] = clean_text(df_risk["pol lookup"])
    df_risk["ORIGINAL_X_COORDINATE"] = clean_text(df_risk["ORIGINAL_X_COORDINATE"])
    mask_x_kosong_sebelum = df_risk["ORIGINAL_X_COORDINATE"].eq("")
    jumlah_x_kosong_sebelum = mask_x_kosong_sebelum.sum()
    lookup_x_from_pol_certif = (
        df_risk.loc[
            (df_risk["POL + Certif"] != "") &
            (df_risk["ORIGINAL_X_COORDINATE"] != ""),
            ["POL + Certif", "ORIGINAL_X_COORDINATE"]
        ]
        .drop_duplicates(subset=["POL + Certif"], keep="first")
        .set_index("POL + Certif")["ORIGINAL_X_COORDINATE"]
    )
    nilai_x_dari_pol_lookup = df_risk.loc[
        mask_x_kosong_sebelum & df_risk["pol lookup"].ne(""),
        "pol lookup"
    ].map(lookup_x_from_pol_certif)
    mask_ada_hasil_x = (
        nilai_x_dari_pol_lookup.notna()
        & nilai_x_dari_pol_lookup.astype(str).str.strip().ne("")
    )
    df_risk.loc[
        nilai_x_dari_pol_lookup[mask_ada_hasil_x].index,
        "ORIGINAL_X_COORDINATE"
    ] = nilai_x_dari_pol_lookup[mask_ada_hasil_x]
    y_raw = df_risk["ORIGINAL_Y_COORDINATE"].astype("string")
    x_raw = df_risk["ORIGINAL_X_COORDINATE"].astype("string")
    y_clean = y_raw.fillna("").str.strip()
    x_clean = x_raw.fillna("").str.strip()
    y_kosong = y_clean.eq("")
    x_kosong = x_clean.eq("")
    y_ada_spasi = (~y_kosong) & y_raw.fillna("").ne(y_clean)
    x_ada_spasi = (~x_kosong) & x_raw.fillna("").ne(x_clean)
    y_double_minus = (~y_kosong) & y_clean.str.startswith("--", na=False)
    x_double_minus = (~x_kosong) & x_clean.str.startswith("--", na=False)
    def decimal_lebih_dari_4(s):
        s = s.fillna("").astype("string").str.strip()
        decimal_part = s.str.extract(r"\.(\d+)", expand=False)
        return decimal_part.fillna("").str.len() > 4
    y_decimal_error = (~y_kosong) & decimal_lebih_dari_4(y_clean)
    x_decimal_error = (~x_kosong) & decimal_lebih_dari_4(x_clean)
    y_num = pd.to_numeric(y_clean, errors="coerce")
    x_num = pd.to_numeric(x_clean, errors="coerce")
    y_bukan_angka = (~y_kosong) & y_num.isna()
    x_bukan_angka = (~x_kosong) & x_num.isna()
    y_range_error = (~y_kosong) & y_num.notna() & ~y_num.between(95, 142, inclusive="both")
    x_range_error = (~x_kosong) & x_num.notna() & ~x_num.between(-12, 7, inclusive="both")
    mask_coordinate_error = (
        y_ada_spasi |
        x_ada_spasi |
        y_double_minus |
        x_double_minus |
        y_decimal_error |
        x_decimal_error |
        y_bukan_angka |
        x_bukan_angka |
        y_range_error |
        x_range_error
    )
    kolom_output = [
        "POLICY_NUMBER",
        "LOCATION_NUMBER",
        "POL + Certif",
        "ORIGINAL_Y_COORDINATE",
        "ORIGINAL_X_COORDINATE",
        "STREET"
    ]
    risk_coordinate_error = df_risk.loc[
        mask_coordinate_error,
        kolom_output
    ].copy()
    risk_coordinate_error.insert(5, "ORIGINAL_Y_COORDINATE REV", "")
    risk_coordinate_error.insert(6, "ORIGINAL_X_COORDINATE REV", "")
    risk_coordinate_error = risk_coordinate_error.reset_index(drop=True)
    print("Jumlah row coordinate error:", len(risk_coordinate_error))
    df_risk.columns = df_risk.columns.str.strip()
    mapping.columns = mapping.columns.str.strip()


    df_risk["OCCUPANCY_CODE"] = (
        df_risk["OCCUPANCY_CODE"]
        .astype("string")
        .fillna("")
        .str.strip()
    )
    Naics["NAICS Code"] = (
        Naics["NAICS Code"]
        .astype("string")
        .fillna("")
        .str.strip()
    )
    mask_occ_kosong = df_risk["OCCUPANCY_CODE"].eq("")
    mask_occ_not_in_mapping = (
        ~mask_occ_kosong
        & ~df_risk["OCCUPANCY_CODE"].isin(Naics["NAICS Code"])
    )
    print("Jumlah OCCUPANCY_CODE tidak ada di mapping:", mask_occ_not_in_mapping.sum())
    kolom_output = [    "POLICY_NUMBER",    "LOCATION_NUMBER",    "POL + Certif",    "OCCUPANCY_CODE"]
    check_risk_occ_code = df_risk.loc[mask_occ_not_in_mapping, kolom_output].copy()
    check_risk_occ_code["OJK CODE"] = ""
    check_risk_occ_code = check_risk_occ_code.reset_index(drop=True)
    df_riskfin.columns = df_riskfin.columns.str.strip()
    polseq_risk = (
        df_risk["POLICY_NUMBER"].astype("string").str.strip()
        + "-"
        + df_risk["RISK_SEQUENCE_NUMBER"].astype("string").str.strip()
    )
    if "pol+seq" in df_risk.columns:
        df_risk = df_risk.drop(columns=["pol+seq"])
    df_risk.insert(2, "pol+seq", polseq_risk)
    polseq_riskfin = (
        df_riskfin["POLICY_NUMBER"].astype("string").str.strip()
        + "-"
        + df_riskfin["RISK_SEQUENCE_NUMBER"].astype("string").str.strip()
    )
    if "pol+seq" in df_riskfin.columns:
        df_riskfin = df_riskfin.drop(columns=["pol+seq"])
    df_riskfin.insert(2, "pol+seq", polseq_riskfin)
    mask_risk_not_in_riskfin = ~df_risk["pol+seq"].isin(df_riskfin["pol+seq"])
    risk_polseq_not_in_riskfin = df_risk.loc[mask_risk_not_in_riskfin].copy()
    mask_riskfin_not_in_risk = ~df_riskfin["pol+seq"].isin(df_risk["pol+seq"])
    riskfin_polseq_not_in_risk = df_riskfin.loc[mask_riskfin_not_in_risk].copy()
    risk_polseq_not_in_riskfin = risk_polseq_not_in_riskfin.reset_index(drop=True)
    riskfin_polseq_not_in_risk = riskfin_polseq_not_in_risk.reset_index(drop=True)
    print("Jumlah pol+seq df_risk yang tidak ada di df_riskfin:",
          len(risk_polseq_not_in_riskfin))
    print("Jumlah pol+seq df_riskfin yang tidak ada di df_risk:",
          len(riskfin_polseq_not_in_risk))

    return {
        "df_acc": df_acc,
        "df_head": df_head,
        "df_pol": df_pol,
        "df_polfin": df_polfin,
        "df_ri": df_ri,
        "df_risk": df_risk,
        "df_riskfin": df_riskfin,
        "df_secmod": df_secmod,
        "df_redsconj": df_redsconj,

        "df_pol_dup": df_pol_dup,
        "risk_coordinate_error": risk_coordinate_error,
        "check_risk_occ_code": check_risk_occ_code,
        "risk_polseq_not_in_riskfin": risk_polseq_not_in_riskfin,
        "riskfin_polseq_not_in_risk": riskfin_polseq_not_in_risk,
    }
