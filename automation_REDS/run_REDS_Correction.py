from syntax_correction.main_correction import main_correction
import time
import datetime

input_sheet = r"C:\Users\CRISTO.CRISTO\OneDrive - Zurich APAC\Folder REDS\6M\Input Sheet_REDS_6M.xlsx"
correction_file = r"C:\Users\CRISTO.CRISTO\OneDrive - Zurich APAC\Folder REDS\6M\correction.xlsx"

if __name__ == "__main__":
    print("🚀 Starting REDS CORRECTION...")
    start = time.time()

    main_correction(input_sheet, correction_file)

    elapsed = time.time() - start
    print(f"\n⏱️ Total runtime: {datetime.timedelta(seconds=int(elapsed))}")