import re
from pathlib import Path

from docx import Document
from docx.oxml.ns import qn


EXAMPLE_PATTERN = re.compile(
    r"^\s*example\b(?:\s+\d+)?(?:\s*[:.]\s*)?(.*)$",
    re.IGNORECASE | re.MULTILINE,
)
ANSWER_PATTERN = re.compile(r"^\s*answer\b\s*:?\s*(.*)$", re.IGNORECASE)
RESULT_PATTERN = re.compile(r"^\s*wynik\s*:\s*(.*)$", re.IGNORECASE)
ODP_PATTERN = re.compile(r"^\s*odp\s*:\s*(.*)$", re.IGNORECASE)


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


def extract_document_text(path: Path) -> str:
    document = Document(path)
    blocks = []

    for element in document.element.body:
        if element.tag == qn("w:p"):
            blocks.append(paragraph_text(element))
        elif element.tag == qn("w:tbl"):
            for row in element.findall(qn("w:tr")):
                cells = []
                for cell in row.findall(qn("w:tc")):
                    cells.append(
                        "\n".join(
                            paragraph_text(paragraph)
                            for paragraph in cell.findall(qn("w:p"))
                        )
                    )
                blocks.append("\t".join(cells))

    return "\n".join(blocks)


def parse_tasks(text: str) -> tuple[list[tuple[str, str]], int]:
    example_marker = re.compile(
        r"^\s*(?:example\b(?:\s+\d+)?|przykład\b\s*\d*)\s*[:.]?\s*$",
        re.IGNORECASE | re.MULTILINE,
    )
    if example_marker.search(text):
        return parse_labeled_sections(text, example_marker)

    if not EXAMPLE_PATTERN.search(text):
        return parse_result_tasks(text)

    tasks = []
    prompt_lines = None
    skipped_examples = 0

    for line in text.splitlines():
        example_match = EXAMPLE_PATTERN.match(line)
        if example_match:
            if prompt_lines is not None:
                skipped_examples += 1
            prompt_lines = []
            if example_match.group(1).strip():
                prompt_lines.append(example_match.group(1).strip())
            continue

        if prompt_lines is None:
            continue

        answer_match = ANSWER_PATTERN.match(line)
        if answer_match:
            prompt = "\n".join(prompt_lines).strip()
            answer = answer_match.group(1).strip()
            if not prompt or not answer:
                skipped_examples += 1
            else:
                tasks.append((prompt, answer))
            prompt_lines = None
        else:
            prompt_lines.append(line)

    if prompt_lines is not None:
        skipped_examples += 1
    if not tasks:
        raise ValueError(
            "Dokument nie zawiera zadań w formacie Example/Answer ani treści zakończonych znacznikiem Wynik:."
        )
    return tasks, skipped_examples


def parse_result_tasks(text: str) -> tuple[list[tuple[str, str]], int]:
    tasks = []
    prompt_lines = []
    pending_prompt = ""
    awaiting_answer = False
    skipped_results = 0

    for line in text.splitlines():
        result_match = RESULT_PATTERN.match(line)
        if result_match:
            if awaiting_answer:
                skipped_results += 1

            pending_prompt = "\n".join(prompt_lines).strip()
            prompt_lines = []
            answer = result_match.group(1).strip()
            if answer:
                if pending_prompt:
                    tasks.append((pending_prompt, answer))
                else:
                    skipped_results += 1
                pending_prompt = ""
                awaiting_answer = False
            else:
                awaiting_answer = True
            continue

        if awaiting_answer:
            answer = line.strip()
            if not answer:
                continue
            if pending_prompt:
                tasks.append((pending_prompt, answer))
            else:
                skipped_results += 1
            pending_prompt = ""
            awaiting_answer = False
            continue

        prompt_lines.append(line)

    if awaiting_answer:
        skipped_results += 1
    elif any(line.strip() for line in prompt_lines):
        skipped_results += 1

    if not tasks:
        raise ValueError("Dokument nie zawiera kompletnych zadań zakończonych znacznikiem Wynik:.")
    return tasks, skipped_results


def parse_labeled_sections(
    text: str,
    example_marker: re.Pattern[str],
) -> tuple[list[tuple[str, str]], int]:
    tasks = []
    skipped_sections = 0
    markers = list(example_marker.finditer(text))

    for index, marker in enumerate(markers):
        section_end = (
            markers[index + 1].start()
            if index + 1 < len(markers)
            else len(text)
        )
        section = text[marker.end():section_end].strip()
        lines = section.splitlines()

        odp_index = next(
            (
                line_index
                for line_index, line in enumerate(lines)
                if ODP_PATTERN.match(line) or ANSWER_PATTERN.match(line)
            ),
            None,
        )
        if odp_index is None:
            skipped_sections += 1
            continue

        prompt = "\n".join(lines[:odp_index]).strip()
        odp_match = ODP_PATTERN.match(lines[odp_index])
        answer_match = ANSWER_PATTERN.match(lines[odp_index])
        answer = (
            odp_match.group(1).strip()
            if odp_match
            else answer_match.group(1).strip()
        )

        if not prompt or not answer:
            skipped_sections += 1
            continue
        tasks.append((prompt, answer))

    if not tasks:
        raise ValueError("Dokument nie zawiera kompletnych sekcji zadań i odpowiedzi.")
    return tasks, skipped_sections
