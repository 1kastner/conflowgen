from __future__ import annotations

import subprocess
from pathlib import Path

import openpyxl.workbook
import openpyxl.worksheet.worksheet

from conflowgen import metadata
from conflowgen.cli.spreadsheet.workbook_utils import create_sheet

SPREADSHEET_TEMPLATE_VERSION = "0.0.2"


def _get_latest_commit_metadata() -> tuple[str, str, str]:
    unavailable = ("Unavailable", "Unavailable", "Unavailable")
    try:
        result = subprocess.run(
            ["git", "log", "-1", "--format=%H%x1f%cI%x1f%s"],
            cwd=Path(__file__).resolve().parents[3],
            check=True,
            capture_output=True,
            text=True,
        )
    except (FileNotFoundError, subprocess.CalledProcessError):
        return unavailable

    commit_metadata = result.stdout.rstrip("\n").split("\x1f", maxsplit=2)
    if len(commit_metadata) != 3 or not commit_metadata[0] or not commit_metadata[1]:
        return unavailable

    commit_hash, commit_date, commit_subject = commit_metadata
    return commit_hash[:12], commit_date, commit_subject


def create_metadata_sheet(
    workbook: openpyxl.workbook.Workbook,
) -> openpyxl.worksheet.worksheet.Worksheet:
    """Append the worksheet describing the ConFlowGen package metadata."""

    commit_hash, commit_date, commit_subject = _get_latest_commit_metadata()

    metadata_sheet = create_sheet(workbook, "ConFlowGen metadata")
    
    metadata_sheet["B4"] = "Version"
    metadata_sheet["C4"] = metadata.__version__
    metadata_sheet["B5"] = "Description"
    metadata_sheet["C5"] = metadata.__description__
    metadata_sheet["B6"] = "Template format version"
    metadata_sheet["C6"] = SPREADSHEET_TEMPLATE_VERSION
    metadata_sheet["B8"] = "Latest commit"
    metadata_sheet["C8"] = commit_hash
    metadata_sheet["B9"] = "Commit date"
    metadata_sheet["C9"] = commit_date
    metadata_sheet["B10"] = "Commit subject"
    metadata_sheet["C10"] = commit_subject
    return metadata_sheet
