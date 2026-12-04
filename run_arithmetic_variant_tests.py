import argparse
import re
import subprocess
import sys
from pathlib import Path
from zipfile import ZipFile
from xml.etree import ElementTree as ET

from docx import Document
from docx.oxml.ns import qn

from task_images import generate_task_images

ODT_NAMESPACES = {
    "office": "urn:oasis:names:tc:opendocument:xmlns:office:1.0",
    "table": "urn:oasis:names:tc:opendocument:xmlns:table:1.0",
    "text": "urn:oasis:names:tc:opendocument:xmlns:text:1.0",
}
PAGE_HEADER_PATTERN = re.compile(
    r"^\s*Arytmetyka z dźwiękiem.*Page\s+\d+\s+of\s+\d+\s*$",
    re.IGNORECASE,
)


def element_text(element) -> str:
    parts = []

    def visit(node) -> None:
        if node.text:
            parts.append(node.text)
        for child in node:
            local_name = child.tag.rsplit("}", 1)[-1]
            if local_name == "s":
                count = int(child.get(f"{{{ODT_NAMESPACES['text']}}}c", "1"))
                parts.append(" " * count)
            elif local_name == "tab":
                parts.append("\t")
            elif local_name == "line-break":
                parts.append("\n")
            else:
                visit(child)
            if child.tail:
                parts.append(child.tail)

    visit(element)
    return "".join(parts)


def extract_odt_blocks(path: Path) -> list[tuple[str, object]]:
    with ZipFile(path) as archive:
        root = ET.fromstring(archive.read("content.xml"))

    body = root.find("./office:body/office:text", ODT_NAMESPACES)
    if body is None:
        raise ValueError("Dokument ODT nie zawiera treści tekstowej.")

    blocks = []
    for element in body:
        local_name = element.tag.rsplit("}", 1)[-1]
        if local_name in {"p", "h"}:
            blocks.append(("paragraph", element_text(element)))
        elif local_name == "table":
            rows = []
            for row in element.findall(".//table:table-row", ODT_NAMESPACES):
                cells = []
                for cell in row:
                    if cell.tag.rsplit("}", 1)[-1] in {
                        "table-cell",
                        "covered-table-cell",
                    }:
                        cell_paragraphs = cell.findall(
                            ".//text:p", ODT_NAMESPACES
                        )
                        cells.append(
                            "\n".join(element_text(paragraph) for paragraph in cell_paragraphs).strip()
                        )
                if cells:
                    rows.append(cells)
            blocks.append(("table", rows))
    return blocks


def paragraph_text(element) -> str:
    parts = []
    for child in element.iter():
        if child.tag == qn("w:t"):
            parts.append(child.text or "")
        elif child.tag == qn("w:tab"):
            parts.append("\t")
        elif child.tag == qn("w:br"):
            parts.append("\n")
    return "".join(parts)


def extract_docx_blocks(path: Path) -> list[tuple[str, object]]:
    document = Document(path)
    blocks = []
    for element in document.element.body:
        if element.tag == qn("w:p"):
            blocks.append(("paragraph", paragraph_text(element)))
        elif element.tag == qn("w:tbl"):
            rows = []
            for row in element.findall(qn("w:tr")):
                cells = []
                for cell in row.findall(qn("w:tc")):
                    cells.append(
                        "\n".join(
                            paragraph_text(paragraph)
                            for paragraph in cell.findall(qn("w:p"))
                        ).strip()
                    )
                rows.append(cells)
            blocks.append(("table", rows))
    return blocks


def extract_blocks(path: Path) -> list[tuple[str, object]]:
    suffix = path.suffix.lower()
    if suffix == ".odt":
        return extract_odt_blocks(path)
    if suffix == ".docx":
        return extract_docx_blocks(path)
    raise ValueError("Obsługiwane są pliki .odt i .docx.")


def parse_variants(blocks: list[tuple[str, object]]) -> list[tuple[str, str]]:
    variants = []
    preceding_paragraphs = []

    for block_type, content in blocks:
        if block_type == "paragraph":
            text = str(content).strip()
            if text and not PAGE_HEADER_PATTERN.match(text):
                preceding_paragraphs.append(text)
            continue

        rows = content
        if not rows:
            continue

        header_row_index = next(
            (
                index
                for index, row in enumerate(rows)
                if any("przypadek" in cell.casefold() for cell in row)
                and any(cell.casefold().startswith("wynik") for cell in row)
            ),
            None,
        )
        if header_row_index is None:
            preceding_paragraphs = []
            continue

        headers = rows[header_row_index]
        case_index = next(
            index for index, cell in enumerate(headers)
            if "przypadek" in cell.casefold()
        )
        answer_index = next(
            index for index, cell in enumerate(headers)
            if cell.casefold().startswith("wynik")
        )
        input_index = next(
            (
                index
                for index, cell in enumerate(headers)
                if index not in {case_index, answer_index}
                and "obliczen" not in cell.casefold()
            ),
            None,
        )
        if input_index is None:
            raise ValueError("Tabela wariantów nie zawiera kolumny z danymi wejściowymi.")

        task_prompt = "\n".join(preceding_paragraphs).strip()
        preceding_paragraphs = []
        if not task_prompt:
            raise ValueError("Nie znaleziono treści zadania przed tabelą wariantów.")

        for row in rows[header_row_index + 1:]:
            if max(case_index, answer_index, input_index) >= len(row):
                continue
            case_name = row[case_index].strip()
            input_value = row[input_index].strip()
            correct_answer = row[answer_index].strip()
            if not case_name or not input_value or not correct_answer:
                continue

            input_label = headers[input_index].strip()
            prompt = (
                f"{task_prompt}\n\n"
                f"Wariant: {case_name}\n"
                f"{input_label}: {input_value}"
            )
            variants.append((prompt, correct_answer))

    if not variants:
        raise ValueError("Dokument nie zawiera kompletnych tabel wariantów.")
    return variants


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Wysyła warianty zadań z ODT/DOCX do modeli i zapisuje wyniki w MySQL."
    )
    parser.add_argument(
        "--input",
        type=Path,
        default=Path(__file__).with_name("SO_zadania_3_warianty.docx"),
        help="Dokument ODT lub DOCX z tabelami wariantów.",
    )
    parser.add_argument(
        "--image-output",
        type=Path,
        default=Path("obrazy_wariantow_arytmetyki2"),
        help="Folder na obrazy wariantów wysyłane do modeli.",
    )
    parser.add_argument(
        "--start",
        type=int,
        default=1,
        help="Numer pierwszego wariantu do uruchomienia (1-based).",
    )
    args = parser.parse_args()

    if not args.input.is_file():
        parser.error(f"Nie znaleziono dokumentu: {args.input}")

    runner_path = Path(__file__).with_name("compare_models_and_save_results.py")
    if not runner_path.is_file():
        parser.error(f"Nie znaleziono pliku compare_models_and_save_results.py: {runner_path}")

    try:
        variants = parse_variants(extract_blocks(args.input))
    except Exception as exc:
        parser.error(f"Nie można odczytać wariantów z dokumentu: {exc}")

    if args.start < 1 or args.start > len(variants):
        parser.error(f"--start musi być w zakresie 1..{len(variants)}.")

    failed_variants = []
    selected_variants = variants[args.start - 1:]
    for variant_number, (prompt, correct_answer) in enumerate(
        selected_variants, start=args.start
    ):
        print(
            f"\n=== Wariant {variant_number}/{len(variants)} ===",
            flush=True,
        )
        try:
            image_path, _ = generate_task_images(
                prompt, args.image_output, variant_number
            )
        except Exception as exc:
            failed_variants.append(variant_number)
            print(f"Nie udało się wygenerować obrazu: {exc}")
            continue

        result = subprocess.run(
            [
                sys.executable,
                str(runner_path),
                "--prompt",
                prompt,
                "--image",
                str(image_path),
                "--correct-answer",
                correct_answer,
            ],
            check=False,
        )
        if result.returncode != 0:
            failed_variants.append(variant_number)

    if failed_variants:
        print(
            "\nNiepowodzenie dla wariantów: "
            + ", ".join(map(str, failed_variants))
        )
        raise SystemExit(1)

    print(
        f"\nPrzetworzono warianty {args.start}-{len(variants)} "
        f"(łącznie {len(selected_variants)})."
    )
    print("Wyniki zapisano w bazie MySQL.")
    print(f"Obrazy zapisano w: {args.image_output.resolve()}")


if __name__ == "__main__":
    main()
