from pathlib import Path
import pandas as pd

from . import REDS


OUTPUT_SHEETS = {
    "df_pol_dup": "pol",
    "risk_coordinate_error": "risk coordinate",
    "check_risk_occ_code": "occ code",
    "risk_polseq_not_in_riskfin": "pol risk not in riskfin",
    "riskfin_polseq_not_in_risk": "pol riskfin not in risk",
}



def _get_output_folder(input_path):
    path_df = pd.read_excel(
        input_path,
        sheet_name="Path",
        engine="openpyxl",
        header=None,
        dtype=str,
    ).dropna(how="all")

    config = {}
    for _, row in path_df.iterrows():
        key = "" if pd.isna(row.iloc[0]) else str(row.iloc[0]).replace("\r", "").replace("\n", "").strip()
        value = "" if len(row) < 2 or pd.isna(row.iloc[1]) else str(row.iloc[1]).replace("\r", "").replace("\n", "").strip()
        if key:
            config[key] = value

    output_folder = config.get("Output", "")
    if not output_folder:
        raise ValueError("Path Output tidak ditemukan / kosong di sheet Path.")
    return Path(output_folder)


def main(input_path):
    if not input_path or not str(input_path).strip():
        raise ValueError("input_path wajib diisi (tidak boleh kosong).")

    input_file = Path(input_path)

    if not input_file.exists():
        raise FileNotFoundError(f"Input file tidak ditemukan: {input_file}")

    output_folder = _get_output_folder(input_file)
    output_folder.mkdir(parents=True, exist_ok=True)
    output_file = output_folder / "correction.xlsx"

    print(f"Input file : {input_file}")
    print(f"Output file: {output_file}")

    result = REDS.process(input_file)

    with pd.ExcelWriter(output_file, engine="openpyxl") as writer:
        for df_name, sheet_name in OUTPUT_SHEETS.items():
            result[df_name].to_excel(writer, sheet_name=sheet_name, index=False)

    print("✅ Output berhasil dibuat:", output_file)
    return output_file
