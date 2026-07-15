import os
import pandas as pd

from openpyxl import load_workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter

from syntax.MYP import MYPProcessor


def get_params(input_path):

    df = pd.read_excel(
        input_path,
        sheet_name="Path",
        header=None
    )

    params = {}

    for _, row in df.iterrows():

        if pd.notna(row[0]):

            key = str(row[0]).strip()
            value = row[1]

            params[key] = value

    return params


def format_excel(output_file):

    wb = load_workbook(output_file)
    ws = wb.active

    blue_fill = PatternFill(
        fill_type="solid",
        fgColor="4F81BD"
    )

    green_fill = PatternFill(
        fill_type="solid",
        fgColor="92D050"
    )

    red_font = Font(
        color="FF0000",
        bold=True
    )

    header_font = Font(
        bold=True,
        color="FFFFFF"
    )

    new_columns = [
        "NAICS Code_New",
        "HG",
        "Global Segment",
        "Sustainability Checking Based on Insured Name",
        "Sustainability Checking Based on NAICS Code",
        "Autofac + Fac",
        "Rasio Kerugian ≤ 2,000 % dan/atau Nilai Klaim ≤ Rp 100,000,000.-",
        "Polis harus masuk COB Property ",
        "Mempunyai Total Harga Pertanggungan ≤ Rp 50,000,000,000",
        "Mempunyai kode okupasi tunggal sesuai lampiran",
        "Okupasi Gudang (29371): Collateral max 30M, Non Collateral max 15M",
        "Semua Polis Non Fakultatif",
        "Polis Tidak sesi ke KARK & KPIAI - TS",
        "Occupancy not energy and techincal risk",
        "Occupancy not declined risk an special attention risk",
        "Not HG 5",
        "Remarks"
    ]

    # =====================================================
    # FORMAT HEADER
    # =====================================================

    for cell in ws[1]:

        cell.font = header_font

        if cell.value in new_columns:
            cell.fill = green_fill
        else:
            cell.fill = blue_fill

    # =====================================================
    # FORMAT HIT & NOT PASS
    # =====================================================

    for row in ws.iter_rows(min_row=2):

        for cell in row:

            value = str(cell.value).strip().upper()

            if value in [
                "HIT",
                "NOT PASS"
            ]:
                cell.font = red_font

    # =====================================================
    # AUTO WIDTH
    # =====================================================

    for column in ws.columns:

        max_length = 0

        column_letter = get_column_letter(
            column[0].column
        )

        for cell in column:

            try:

                if cell.value is not None:

                    max_length = max(
                        max_length,
                        len(str(cell.value))
                    )

            except Exception:
                pass

        adjusted_width = min(
            max_length + 3,
            80
        )

        ws.column_dimensions[
            column_letter
        ].width = adjusted_width

    # =====================================================
    # FREEZE HEADER
    # =====================================================

    ws.freeze_panes = "A2"

    wb.save(output_file)


def main(input_path):

    print("=" * 80)
    print("STARTING MYP AUTOMATION")
    print("=" * 80)

    # =====================================================
    # READ PARAMETERS
    # =====================================================

    params = get_params(input_path)

    month = int(params["Month"])
    file_path = str(params["File RRA"]).strip()
    output_folder = str(params["Output"]).strip()

    print(f"Month       : {month}")
    print(f"Source File : {file_path}")
    print(f"Output Path : {output_folder}")

    # =====================================================
    # READ INPUT SHEETS
    # =====================================================

    print("\nReading Mapping...")

    df_mapping = pd.read_excel(
        input_path,
        sheet_name="Mapping"
    )

    print("Reading NAICS Sustainability...")

    df_naics = pd.read_excel(
        input_path,
        sheet_name="NAICS Code Sustainablity"
    )

    print("Reading List OCC...")

    df_occ = pd.read_excel(
        input_path,
        sheet_name="List Occ"
    )

    print("Reading Special Attention OCC...")

    df_special_occ = pd.read_excel(
        input_path,
        sheet_name="Special Attention OCC"
    )

    print("Reading Claim...")

    df_claim = pd.read_excel(
        input_path,
        sheet_name="Claim"
    )

    # =====================================================
    # READ SOURCE DATA
    # =====================================================

    print("\nReading Data Sheet...")

    df_data = pd.read_excel(
        file_path,
        sheet_name="Data"
    )

    print(
        f"Rows Before Process : {len(df_data):,}"
    )

    # =====================================================
    # RUN PROCESSOR
    # =====================================================

    processor = MYPProcessor(
        df_data=df_data,
        df_mapping=df_mapping,
        df_naics=df_naics,
        df_occ=df_occ,
        df_special_occ=df_special_occ,
        df_claim=df_claim,
        month=month
    )

    result = processor.run()

    print(
        f"Rows After Process : {len(result):,}"
    )

    # =====================================================
    # REORDER NEW COLUMNS
    # =====================================================

    new_columns = [
        "NAICS Code_New",
        "HG",
        "Global Segment",
        "Sustainability Checking Based on Insured Name",
        "Sustainability Checking Based on NAICS Code",
        "Autofac + Fac",
        "Rasio Kerugian ≤ 2,000 % dan/atau Nilai Klaim ≤ Rp 100,000,000.-",
        "Polis harus masuk COB Property ",
        "Mempunyai Total Harga Pertanggungan ≤ Rp 50,000,000,000",
        "Mempunyai kode okupasi tunggal sesuai lampiran",
        "Okupasi Gudang (29371): Collateral max 30M, Non Collateral max 15M",
        "Semua Polis Non Fakultatif",
        "Polis Tidak sesi ke KARK & KPIAI - TS",
        "Occupancy not energy and techincal risk",
        "Occupancy not declined risk an special attention risk",
        "Not HG 5",
        "Remarks"
    ]

    original_columns = [
        col
        for col in result.columns
        if col not in new_columns
    ]

    result = result[
        original_columns + new_columns
    ]

    # =====================================================
    # CREATE OUTPUT FILE
    # =====================================================

    os.makedirs(
        output_folder,
        exist_ok=True
    )

    output_file = os.path.join(
        output_folder,
        f"MYP_{month}M.xlsx"
    )

    print("\nWriting Output Excel...")

    result.to_excel(
        output_file,
        index=False
    )

    print("Formatting Excel...")

    format_excel(output_file)

    print("\n✅ MYP AUTOMATION COMPLETED")
    print(f"Output File : {output_file}")