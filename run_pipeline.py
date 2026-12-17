"""Run the whole pipeline: generate -> database + SQL indicators + Benford -> model -> exports -> Excel template.

    python run_pipeline.py            # add --n 2000 or --cro-csv file.csv to pass through to the generator
"""
import subprocess
import sys
from pathlib import Path

SRC = Path(__file__).resolve().parent / "src"
STEPS = ["generate_data.py", "build_database.py", "risk_model.py", "export_powerbi.py", "build_excel_template.py"]

for i, step in enumerate(STEPS, 1):
    print(f"\n=== [{i}/{len(STEPS)}] {step} ===", flush=True)
    args = sys.argv[1:] if step == "generate_data.py" else []
    subprocess.run([sys.executable, str(SRC / step), *args], check=True, cwd=SRC.parent)
print("\nDone. Next: build the Power BI report (docs/dashboard_spec.md) and add the Excel macro (see the About sheet).")
