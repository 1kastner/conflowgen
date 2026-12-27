#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
WORKBOOK="${1:-${SCRIPT_DIR}/SpreadsheetInterface_Pipeline.xlsx}"
DATABASE="${WORKBOOK%.xlsx}.sqlite"
START_DATE="${START_DATE:-$(date +%F)}"
END_DATE="${END_DATE:-}"
PYTHON="${PYTHON:-python}"
CONFLOWGEN="${CONFLOWGEN:-conflowgen}"

echo "Create a fresh input workbook: ${WORKBOOK}"
"${CONFLOWGEN}" create_input_spreadsheet "${WORKBOOK}" --overwrite

"${PYTHON}" - "${WORKBOOK}" "${START_DATE}" "${END_DATE}" <<'PY'
import datetime
import sys

from openpyxl import load_workbook

workbook_path, start_date_text, end_date_text = sys.argv[1:]
start_date = datetime.date.fromisoformat(start_date_text)
end_date = (
    datetime.date.fromisoformat(end_date_text)
    if end_date_text
    else start_date + datetime.timedelta(days=30)
)
workbook = load_workbook(workbook_path)
sheet = workbook["Container flow generation"]
values = {"start_date": start_date, "end_date": end_date}
found = set()
for row in range(1, sheet.max_row + 1):
    key = sheet.cell(row=row, column=2).value
    if key in values:
        sheet.cell(row=row, column=3, value=values[key])
        found.add(key)
missing = set(values) - found
if missing:
    raise RuntimeError(f"Missing generation properties: {sorted(missing)}")
workbook.save(workbook_path)
workbook.close()
print(f"Set scenario dates: {start_date} to {end_date}")
PY

echo "Run previews"
"${CONFLOWGEN}" create_previews "${WORKBOOK}" "${DATABASE}" --overwrite

echo "Generate container flow, CSV export, and analyses"
"${CONFLOWGEN}" create_container_flow "${WORKBOOK}" "${DATABASE}" --analyses --overwrite

echo "Pipeline complete. Outputs are next to ${WORKBOOK}"
