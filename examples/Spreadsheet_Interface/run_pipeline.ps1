[CmdletBinding()]
param(
    [string]$WorkbookPath = (Join-Path $PSScriptRoot "SpreadsheetInterface_Pipeline.xlsx"),
    [string]$StartDate = (Get-Date -Format "yyyy-MM-dd"),
    [string]$EndDate = ""
)

if ([string]::IsNullOrWhiteSpace($EndDate)) {
    $StartDateValue = [datetime]::ParseExact($StartDate, "yyyy-MM-dd", $null)
    $EndDate = $StartDateValue.AddDays(30).ToString("yyyy-MM-dd")
}

$ErrorActionPreference = "Stop"
$Python = if ($env:PYTHON) { $env:PYTHON } else { "python" }
$Conflowgen = if ($env:CONFLOWGEN) { $env:CONFLOWGEN } else { "conflowgen" }

function Invoke-Conflowgen {
    & $Conflowgen @args
    if ($LASTEXITCODE -ne 0) {
        throw "ConFlowGen command failed with exit code $LASTEXITCODE"
    }
}

Write-Host "Create a fresh input workbook: $WorkbookPath"
Invoke-Conflowgen create_input_spreadsheet $WorkbookPath --overwrite

$PythonCode = @'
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
'@

$PythonCode | & $Python - $WorkbookPath $StartDate $EndDate
if ($LASTEXITCODE -ne 0) {
    throw "Setting the scenario dates failed with exit code $LASTEXITCODE"
}

Write-Host "Run previews"
Invoke-Conflowgen create_previews "$WorkbookPath" ./SpreadsheetInterface_Pipeline.sqlite --overwrite

Write-Host "Generate container flow, CSV export, and analyses"
Invoke-Conflowgen create_container_flow "$WorkbookPath" ./SpreadsheetInterface_Pipeline.sqlite --analyses --overwrite

Write-Host "Pipeline complete. Outputs are next to $WorkbookPath"
