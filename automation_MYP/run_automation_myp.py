from syntax.main import main
import time
import datetime

input_path = r"C:\Users\CRISTO.CRISTO\OneDrive - Zurich APAC\Folder RRA\6M\Folder MYP\Input Sheet_MYP_7M.xlsx"

if __name__ == "__main__":
    print("🚀 Starting MYP Automation...")

    start = time.time()

    main(input_path)

    elapsed = time.time() - start
    formatted = str(datetime.timedelta(seconds=int(elapsed)))

    print(f"\n⏱️ Total runtime: {formatted}")