from pathlib import Path
import pandas as pd

from . import REDS_correction


def main_correction(input_sheet, correction_file):
    if not input_sheet or not correction_file:
        raise ValueError("input_sheet dan correction_file wajib diisi")

    input_sheet = Path(input_sheet)
    correction_file = Path(correction_file)

    if not input_sheet.exists():
        raise FileNotFoundError(f"Input sheet tidak ditemukan: {input_sheet}")

    if not correction_file.exists():
        raise FileNotFoundError(f"Correction file tidak ditemukan: {correction_file}")

    print(f"Input sheet     : {input_sheet}")
    print(f"Correction file : {correction_file}")

    result, output_folder, base_name = REDS_correction.process_correction(
        input_sheet,
        correction_file
    )

    output_file = output_folder / f"{base_name}.xlsx"

    print(f"Output file     : {output_file}")

    with pd.ExcelWriter(output_file, engine="openpyxl") as writer:
        for name, df in result.items():
            df.to_excel(writer, sheet_name=name, index=False)

    REDS_correction.write_txt_parallel(result, output_folder)

    print("✅ Semua output (Excel + TXT) berhasil dibuat")