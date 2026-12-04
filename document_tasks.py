import re
from pathlib import Path

from docx import Document
from docx.oxml.ns import qn


def extract_pages(path: Path, *, preserve_table_tabs: bool = False) -> list[str]:
    document = Document(path)
    pages = [""]

    for block in document.element.body:
        if block.tag == qn("w:p"):
            for element in block.iter():
                if element.tag == qn("w:t"):
                    pages[-1] += element.text or ""
                elif element.tag == qn("w:tab"):
                    pages[-1] += "\t"
                elif element.tag == qn("w:br"):
                    if element.get(qn("w:type")) == "page":
                        pages.append("")
                    else:
                        pages[-1] += "\n"
                elif element.tag == qn("w:lastRenderedPageBreak"):
                    pages.append("")

            pages[-1] += "\n"
            paragraph_properties = block.find(qn("w:pPr"))
            section_properties = (
                paragraph_properties.find(qn("w:sectPr"))
                if paragraph_properties is not None
                else None
            )
            if section_properties is not None:
                section_type = section_properties.find(qn("w:type"))
                if section_type is None or section_type.get(qn("w:val"), "nextPage") != "continuous":
                    pages.append("")
        elif block.tag == qn("w:tbl"):
            for row in block.findall(qn("w:tr")):
                cells = []
                for cell in row.findall(qn("w:tc")):
                    if preserve_table_tabs:
                        paragraphs = []
                        for paragraph in cell.findall(qn("w:p")):
                            text = "".join(
                                element.text or ""
                                for element in paragraph.iter()
                                if element.tag == qn("w:t")
                            )
                            paragraphs.append(text)
                        cell_text = " ".join(
                            part for part in paragraphs if part
                        ).strip()
                    else:
                        cell_text = "".join(
                            element.text or ""
                            for element in cell.iter(qn("w:t"))
                        ).strip()
                    cells.append(cell_text)

                separator = "\t" if preserve_table_tabs else " "
                pages[-1] += separator.join(cells) + "\n"
        elif block.tag == qn("w:sectPr") and not preserve_table_tabs:
            section_type = block.find(qn("w:type"))
            if section_type is None or section_type.get(qn("w:val"), "nextPage") != "continuous":
                pages.append("")

    return [page.strip() for page in pages if page.strip()]


def parse_task(page_text: str, page_number: int) -> tuple[str, str]:
    answer_marker = re.search(r"\bodp\s*:\s*", page_text, flags=re.IGNORECASE)
    if answer_marker is None:
        raise ValueError(f"Strona {page_number}: brak znacznika 'odp:'.")

    prompt = page_text[:answer_marker.start()].strip()
    correct_answer = page_text[answer_marker.end():].strip()
    if not prompt:
        raise ValueError(f"Strona {page_number}: brak treści zadania przed 'odp:'.")
    if not correct_answer:
        raise ValueError(f"Strona {page_number}: brak prawidłowej odpowiedzi po 'odp:'.")

    return prompt, correct_answer
