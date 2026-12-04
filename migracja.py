import argparse
import os
from pathlib import Path
import tempfile
import xml.etree.ElementTree as ET
from zipfile import ZIP_DEFLATED, ZipFile

import mysql.connector
from dotenv import load_dotenv
from mysql.connector import Error as MySQLError
from openpyxl import Workbook
from openpyxl.cell import WriteOnlyCell
from openpyxl.utils import get_column_letter

from model_results_db import mysql_connection_config


DATABASE_NAME = "llm_results"
TABLE_NAME = "model_results"
MAX_EXCEL_CELL_LENGTH = 32767
CONTENT_TYPES_NS = "http://schemas.openxmlformats.org/package/2006/content-types"
XLSM_WORKBOOK_CONTENT_TYPE = "application/vnd.ms-excel.sheet.macroEnabled.main+xml"

load_dotenv(override=True)


def _write_xlsm(workbook: Workbook, output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(
        prefix=".migracja-",
        dir=output_path.parent,
    ) as temporary_directory:
        temporary_path = Path(temporary_directory)
        xlsx_path = temporary_path / "export.xlsx"
        xlsm_path = temporary_path / "export.xlsm"
        workbook.save(xlsx_path)

        ET.register_namespace("", CONTENT_TYPES_NS)
        with ZipFile(xlsx_path, "r") as source:
            content_types = ET.fromstring(source.read("[Content_Types].xml"))
            workbook_entry = content_types.find(
                f"{{{CONTENT_TYPES_NS}}}Override[@PartName='/xl/workbook.xml']"
            )
            if workbook_entry is None:
                raise ValueError("Nie znaleziono definicji skoroszytu w pliku XLSX.")
            workbook_entry.set("ContentType", XLSM_WORKBOOK_CONTENT_TYPE)
            updated_content_types = ET.tostring(
                content_types,
                encoding="utf-8",
                xml_declaration=True,
            )

            with ZipFile(xlsm_path, "w", ZIP_DEFLATED) as destination:
                for entry in source.infolist():
                    content = (
                        updated_content_types
                        if entry.filename == "[Content_Types].xml"
                        else source.read(entry.filename)
                    )
                    destination.writestr(entry, content)

        try:
            os.replace(xlsm_path, output_path)
        except PermissionError as exc:
            raise PermissionError(
                f"Brak dostępu do {output_path}. Zamknij ten plik w Excelu "
                "i uruchom eksport ponownie albo wskaż inną ścieżkę przez --output."
            ) from exc


def export_results(output_path: Path) -> int:
    config = mysql_connection_config()
    if config["database"] != DATABASE_NAME:
        raise ValueError(
            f"MYSQL_DATABASE musi wskazywać bazę {DATABASE_NAME!r}."
        )

    connection = mysql.connector.connect(**config)
    try:
        cursor = connection.cursor()
        try:
            cursor.execute(f"SELECT * FROM `{TABLE_NAME}` ORDER BY `id`")
            headers = [column[0] for column in cursor.description]

            workbook = Workbook(write_only=True)
            worksheet = workbook.create_sheet(TABLE_NAME)
            worksheet.freeze_panes = "A2"
            worksheet.append(headers)

            exported_rows = 0
            while True:
                rows = cursor.fetchmany(500)
                if not rows:
                    break

                for row in rows:
                    excel_row = []
                    for header, value in zip(headers, row):
                        if isinstance(value, str):
                            if len(value) > MAX_EXCEL_CELL_LENGTH:
                                raise ValueError(
                                    f"Rekord {row[0]} ma w kolumnie {header!r} "
                                    "tekst dłuższy niż limit komórki Excela "
                                    f"({MAX_EXCEL_CELL_LENGTH} znaków)."
                                )
                            cell = WriteOnlyCell(worksheet, value=value)
                            cell.data_type = "s"
                            excel_row.append(cell)
                        else:
                            excel_row.append(value)
                    worksheet.append(excel_row)
                    exported_rows += 1

            last_column = get_column_letter(len(headers))
            worksheet.auto_filter.ref = f"A1:{last_column}{exported_rows + 1}"
            _write_xlsm(workbook, output_path)
            return exported_rows
        finally:
            cursor.close()
    finally:
        connection.close()


def main() -> None:
    parser = argparse.ArgumentParser(
        description=f"Eksportuje {DATABASE_NAME}.{TABLE_NAME} do pliku XLSM."
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path(__file__).with_name("migracja.xlsm"),
        help="Ścieżka pliku wynikowego (domyślnie migracja.xlsm).",
    )
    args = parser.parse_args()

    try:
        exported_rows = export_results(args.output)
    except (MySQLError, OSError, ValueError) as exc:
        parser.error(f"Nie udało się wyeksportować danych: {exc}")

    print(
        f"Wyeksportowano {exported_rows} rekordów z "
        f"{DATABASE_NAME}.{TABLE_NAME} do {args.output.resolve()}."
    )


if __name__ == "__main__":
    main()
