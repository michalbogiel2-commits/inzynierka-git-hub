from pathlib import Path

from openpyxl import Workbook, load_workbook
from openpyxl.worksheet.table import Table, TableStyleInfo


HEADERS = [
    "Nr zadania",
    "Model",
    "Treść zadania",
    "Odpowiedź modelu",
    "Prawidłowa odpowiedź",
]


def save_results(path: Path, rows: list[list[object]]) -> None:
    if path.exists():
        workbook = load_workbook(path)
        worksheet = (
            workbook["Wyniki"]
            if "Wyniki" in workbook.sheetnames
            else workbook.create_sheet("Wyniki")
        )
    else:
        workbook = Workbook()
        worksheet = workbook.active
        worksheet.title = "Wyniki"

    if worksheet.max_row == 1 and worksheet["A1"].value is None:
        for column, header in enumerate(HEADERS, start=1):
            worksheet.cell(row=1, column=column, value=header)
    elif [cell.value for cell in worksheet[1][:len(HEADERS)]] != HEADERS:
        raise ValueError(f"Arkusz 'Wyniki' musi mieć nagłówki: {', '.join(HEADERS)}")

    for row in rows:
        worksheet.append(row)

    worksheet.freeze_panes = "A2"
    worksheet.auto_filter.ref = f"A1:E{worksheet.max_row}"
    for column, width in {"A": 14, "B": 42, "C": 60, "D": 72, "E": 48}.items():
        worksheet.column_dimensions[column].width = width

    table_ref = f"A1:E{worksheet.max_row}"
    if "WynikiTabela" in worksheet.tables:
        worksheet.tables["WynikiTabela"].ref = table_ref
    elif worksheet.max_row > 1:
        table = Table(displayName="WynikiTabela", ref=table_ref)
        table.tableStyleInfo = TableStyleInfo(
            name="TableStyleMedium2",
            showFirstColumn=False,
            showLastColumn=False,
            showRowStripes=True,
            showColumnStripes=False,
        )
        worksheet.add_table(table)

    workbook.save(path)
