"""Portable XLSX exports for the Windows benchmark environment."""
import math
from pathlib import Path

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation


def write_book(path: Path, tables, editable=()):
    book = Workbook()
    book.remove(book.active)
    for title, (rows, fields) in tables.items():
        sheet = book.create_sheet(title)
        sheet.freeze_panes = "B2"
        sheet.sheet_view.showGridLines = False
        fields = fields or list(dict.fromkeys(k for r in rows for k in r))
        sheet.append(fields)
        for row in rows:
            sheet.append([row.get(k) for k in fields])
        widths = []
        for i, field in enumerate(fields, 1):
            letter = get_column_letter(i)
            width = min(68, max(16, len(field)+6, max((len(str(r.get(field, ""))) for r in rows), default=0)+4))
            widths.append(width)
            sheet.column_dimensions[letter].width = width
            options = {"validity": "valid,invalid", "critical_error": "yes,no",
                       "review_status": "pending,approved", "severity": "Critical,Major,Minor",
                       **{k: "1,2,3,4,5" for k in ("math_accuracy", "simplicity", "meaning", "grammar", "naturalness")}}
            if rows and field in editable and field in options:
                rule = DataValidation(type="list", formula1=f'"{options[field]}"', allow_blank=True,
                                      showErrorMessage=True)
                sheet.add_data_validation(rule)
                rule.add(f"{letter}2:{letter}{len(rows)+1}")
        for i, cells in enumerate(sheet.rows, 1):
            height = 32
            for j, cell in enumerate(cells):
                header = i == 1
                entry = fields[j] in editable
                bg = ("11665F" if entry else "173956") if header else (
                    "E3F3FA" if entry else "EDF4F7" if i % 2 == 0 else "FFFFFF")
                cell.fill = PatternFill("solid", fgColor=bg)
                cell.font = Font(name="Calibri", size=10, bold=header,
                                 color="FFFFFF" if header else "085EA3" if entry else "152D40")
                cell.alignment = Alignment(wrap_text=True, vertical="center")
                if isinstance(cell.value, str):
                    cell.data_type = "s"  # Never execute model or reviewer text as formulas.
                    height = max(height, 18*math.ceil(len(cell.value)*1.35/(widths[j]-2))+8)
                elif isinstance(cell.value, float):
                    cell.number_format = "0.0000"
            sheet.row_dimensions[i].height = min(405, height)
        sheet.auto_filter.ref = sheet.dimensions
    temp = path.with_suffix(".tmp.xlsx")
    book.save(temp)
    check = load_workbook(temp, read_only=True)
    try:
        for sheet in check:
            if sheet.max_row != len(tables[sheet.title][0]) + 1:
                raise ValueError(f"Export row count mismatch in {sheet.title}")
    finally:
        check.close()
    temp.replace(path)
