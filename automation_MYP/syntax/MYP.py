import pandas as pd
import numpy as np

from concurrent.futures import ThreadPoolExecutor


class MYPProcessor:

    def __init__(
        self,
        df_data,
        df_mapping,
        df_naics,
        df_occ,
        df_special_occ,
        df_claim,
        month
    ):

        self.df = df_data.copy()

        self.df_mapping = df_mapping.copy()
        self.df_naics = df_naics.copy()
        self.df_occ = df_occ.copy()
        self.df_special_occ = df_special_occ.copy()
        self.df_claim = df_claim.copy()

        self.month = int(month)

    # =====================================================
    # STEP 1 - FILTER MYP
    # =====================================================

    def filter_myp(self):

        self.df["StartDate"] = pd.to_datetime(
            self.df["StartDate"],
            errors="coerce"
        )

        self.df["EndDate"] = pd.to_datetime(
            self.df["EndDate"],
            errors="coerce"
        )

        self.df = self.df[
            self.df["StartDate"].dt.month == self.month
        ].copy()

        self.df["Policy_Period_Month"] = (
            (
                self.df["EndDate"].dt.year
                - self.df["StartDate"].dt.year
            ) * 12
            +
            (
                self.df["EndDate"].dt.month
                - self.df["StartDate"].dt.month
            )
            +
            (
                self.df["EndDate"].dt.day
                - self.df["StartDate"].dt.day
            ) / 30
        )

        self.df = self.df[
            self.df["Policy_Period_Month"] > 18.5
        ].copy()

    # =====================================================
    # STEP 2 - MAPPING OCCUPATION
    # =====================================================

    def create_mapping_columns(self):

        mapping = self.df_mapping.copy()

        mapping["Kode Okupasi"] = (
            mapping["Kode Okupasi"]
            .astype(str)
            .str.strip()
        )

        self.df["OKUPASI_CODE"] = (
            self.df["OKUPASI_CODE"]
            .astype(str)
            .str.strip()
        )

        naics_map = dict(
            zip(
                mapping["Kode Okupasi"],
                mapping["NAICS Code"]
            )
        )

        hg_map = dict(
            zip(
                mapping["Kode Okupasi"],
                mapping["HG"]
            )
        )

        gs_map = dict(
            zip(
                mapping["Kode Okupasi"],
                mapping["Global Segment"]
            )
        )

        self.df["NAICS Code_New"] = (
            self.df["OKUPASI_CODE"]
            .map(naics_map)
        )

        self.df["HG"] = (
            self.df["OKUPASI_CODE"]
            .map(hg_map)
        )

        self.df["Global Segment"] = (
            self.df["OKUPASI_CODE"]
            .map(gs_map)
        )

    # =====================================================
    # STEP 3
    # =====================================================

    def sustainability_name(self):

        keywords = [
            "coal",
            "batu bara",
            "energy"
        ]

        self.df[
            "Sustainability Checking Based on Insured Name"
        ] = np.where(

            self.df["INSURED_NAME"]
            .astype(str)
            .str.lower()
            .apply(
                lambda x: any(
                    keyword in x
                    for keyword in keywords
                )
            ),

            "NOT PASS",
            "PASS"
        )

    # =====================================================
    # STEP 4
    # =====================================================

    def sustainability_naics(self):

        naics_map = dict(
            zip(
                self.df_naics[
                    "NAICS Code related to sustainability"
                ].astype(str),

                self.df_naics[
                    "PASS/NOT PASS"
                ]
            )
        )

        self.df[
            "Sustainability Checking Based on NAICS Code"
        ] = (
            self.df["NAICS Code_New"]
            .astype(str)
            .map(naics_map)
            .fillna("PASS")
        )

    # =====================================================
    # STEP 5
    # =====================================================

    def autofac(self):

        self.df["Autofac + Fac"] = (

            pd.to_numeric(
                self.df[
                    "a (Auto Facility)-AMOUNT"
                ],
                errors="coerce"
            ).fillna(0)

            +

            pd.to_numeric(
                self.df[
                    "FACULTATIVE AMOUNT"
                ],
                errors="coerce"
            ).fillna(0)

        )

    # =====================================================
    # STEP 6
    # =====================================================

    def claim_check(self):

        claim_map = dict(
            zip(
                self.df_claim["Pol + Certi"].astype(str),
                self.df_claim["Total"]
            )
        )

        self.df[
            "Rasio Kerugian ≤ 2,000 % dan/atau Nilai Klaim ≤ Rp 100,000,000.-"
        ] = (

            self.df["NoPolis"]
            .astype(str)
            .map(claim_map)
            .fillna(0)
        )

    # =====================================================
    # STEP 7
    # =====================================================

    def property_check(self):

        self.df[
            "Polis harus masuk COB Property "
        ] = np.where(

            self.df["TOC"]
            .astype(str)
            .str.contains(
                r"Fire|Property",
                case=False,
                na=False
            ),

            "PASS",
            "NOT PASS"
        )

    # =====================================================
    # STEP 8
    # =====================================================

    def total_sum_insured_check(self):

        total = pd.to_numeric(
            self.df["TOTAL"],
            errors="coerce"
        )

        self.df[
            "Mempunyai Total Harga Pertanggungan ≤ Rp 50,000,000,000"
        ] = np.where(
            total <= 50000000000,
            "PASS",
            "NOT PASS"
        )

    # =====================================================
    # STEP 9
    # =====================================================

    def occupancy_single_check(self):

        occ_list = set(
            self.df_occ["List OCC"]
            .astype(str)
        )

        self.df[
            "Mempunyai kode okupasi tunggal sesuai lampiran"
        ] = np.where(

            self.df["OKUPASI_CODE"]
            .astype(str)
            .isin(occ_list),

            "PASS",
            "NOT PASS"
        )

    # =====================================================
    # STEP 10
    # =====================================================

    def warehouse_rule(self):

        def evaluate(row):

            occ = str(row["OKUPASI_CODE"])

            total = pd.to_numeric(
                row["TOTAL"],
                errors="coerce"
            )

            insured = str(
                row["INSURED_NAME"]
            ).upper()

            if occ != "29371":
                return "PASS"

            if total <= 15000000000:
                return "PASS"

            if (
                "BANK" in insured
                and
                "QQ" in insured
            ):
                if total <= 30000000000:
                    return "PASS"

            return "NOT PASS"

        self.df[
            "Okupasi Gudang (29371): Collateral max 30M, Non Collateral max 15M"
        ] = self.df.apply(
            evaluate,
            axis=1
        )

    # =====================================================
    # STEP 11 & 12
    # =====================================================

    def non_facultative_check(self):

        result = np.where(
            self.df["Autofac + Fac"] == 0,
            "PASS",
            "NOT PASS"
        )

        self.df[
            "Semua Polis Non Fakultatif"
        ] = result

        self.df[
            "Polis Tidak sesi ke KARK & KPIAI - TS"
        ] = result

    # =====================================================
    # STEP 13
    # =====================================================

    def global_segment_check(self):

        self.df[
            "Occupancy not energy and techincal risk"
        ] = np.where(

            self.df["Global Segment"]
            .astype(str)
            .str.contains(
                r"Energy|Technical",
                case=False,
                na=False
            ),

            "NOT PASS",
            "PASS"
        )

    # =====================================================
    # STEP 14
    # =====================================================

    def special_attention_check(self):

        special_dict = {}

        for _, row in self.df_special_occ.iterrows():

            special_dict[
                str(
                    row[
                        "Special attention occupancy"
                    ]
                ).strip()
            ] = row["Pass/Not Pass"]

        def lookup(code):

            code = str(code)

            for prefix in sorted(
                special_dict.keys(),
                key=len,
                reverse=True
            ):

                if code.startswith(prefix):
                    return special_dict[prefix]

            return "PASS"

        self.df[
            "Occupancy not declined risk an special attention risk"
        ] = self.df[
            "OKUPASI_CODE"
        ].apply(lookup)

    # =====================================================
    # STEP 15
    # =====================================================

    def hg_check(self):

        self.df[
            "Not HG 5"
        ] = np.where(

            self.df["HG"]
            .astype(str)
            .str.strip()
            == "5",

            "NOT PASS",
            "PASS"
        )

    # STEP 16 - REMARKS
    # =====================================================

    def create_remarks(self):

        checking_columns = [
            "Sustainability Checking Based on Insured Name",
            "Sustainability Checking Based on NAICS Code"
            "Polis harus masuk COB Property ",
            "Mempunyai Total Harga Pertanggungan ≤ Rp 50,000,000,000",
            "Mempunyai kode okupasi tunggal sesuai lampiran",
            "Okupasi Gudang (29371): Collateral max 30M, Non Collateral max 15M",
            "Semua Polis Non Fakultatif",
            "Polis Tidak sesi ke KARK & KPIAI - TS",
            "Occupancy not energy and techincal risk",
            "Occupancy not declined risk an special attention risk",
            "Not HG 5"
        ]

        def generate_remark(row):

            failed_columns = []

            for col in checking_columns:

                value = str(row.get(col, "")).strip().upper()

                if value == "NOT PASS":
                    failed_columns.append(col)

            if failed_columns:

                return (
                    "Not Pass, on "
                    + ", ".join(failed_columns)
                )

            return "Meet KAT A parameter, ok to renew"

        self.df["Remarks"] = self.df.apply(
            generate_remark,
            axis=1
        )
    # =====================================================
    # RUN
    # =====================================================

    def run(self):

        print("Filtering MYP records...")

        self.filter_myp()

        print("Creating Mapping Columns...")

        self.create_mapping_columns()

        with ThreadPoolExecutor(max_workers=10) as executor:

            future1 = executor.submit(
                self.sustainability_name
            )

            future2 = executor.submit(
                self.sustainability_naics
            )

            future3 = executor.submit(
                self.autofac
            )

            future1.result()
            future2.result()
            future3.result()

        self.claim_check()
        self.property_check()
        self.total_sum_insured_check()
        self.occupancy_single_check()
        self.warehouse_rule()
        self.non_facultative_check()
        self.global_segment_check()
        self.special_attention_check()
        self.hg_check()
        self.create_remarks()

        return self.df

