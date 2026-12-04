import argparse
from pathlib import Path
from xml.sax.saxutils import escape

from PIL import Image, ImageDraw, ImageFont

from document_tasks import extract_pages, parse_task

FONT_SIZE = 28
IMAGE_WIDTH = 1000
PADDING = 50
LINE_SPACING = 15


def generate_task_images(task_text: str, output_dir: Path, task_number: int) -> tuple[Path, Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    font_path = Path("C:/Windows/Fonts/arial.ttf")
    font = ImageFont.truetype(str(font_path), FONT_SIZE) if font_path.exists() else ImageFont.load_default()
    bold_font_path = Path("C:/Windows/Fonts/arialbd.ttf")
    bold_font = ImageFont.truetype(str(bold_font_path), FONT_SIZE) if bold_font_path.exists() else font

    canvas = Image.new("RGB", (1, 1), "white")
    draw = ImageDraw.Draw(canvas)
    content_width = IMAGE_WIDTH - 2 * PADDING
    line_height = FONT_SIZE + LINE_SPACING
    cell_padding = 12
    blocks = []
    table_rows = []

    def wrap_text(text: str, max_width: int, selected_font: ImageFont.FreeTypeFont) -> list[str]:
        words = text.split()
        if not words:
            return [""]

        wrapped = []
        current_line = ""
        for word in words:
            candidate = f"{current_line} {word}".strip()
            if draw.textbbox((0, 0), candidate, font=selected_font)[2] <= max_width:
                current_line = candidate
            else:
                if current_line:
                    wrapped.append(current_line)
                current_line = word
        if current_line:
            wrapped.append(current_line)
        return wrapped

    def flush_table() -> None:
        if not table_rows:
            return

        column_count = max(len(row) for row in table_rows)
        column_width = content_width / column_count
        prepared_rows = []
        for row in table_rows:
            padded_cells = row + [""] * (column_count - len(row))
            wrapped_cells = [
                wrap_text(cell, int(column_width) - 2 * cell_padding, font)
                for cell in padded_cells
            ]
            row_height = max(len(cell_lines) for cell_lines in wrapped_cells) * line_height + 2 * cell_padding
            prepared_rows.append((wrapped_cells, row_height))
        blocks.append(("table", column_count, prepared_rows))
        table_rows.clear()

    for line in task_text.splitlines():
        if "\t" in line:
            table_rows.append(line.split("\t"))
            continue

        flush_table()
        if not line.strip():
            blocks.append(("spacer", line_height // 2, None))
        else:
            wrapped = wrap_text(line, content_width, font)
            blocks.append(("paragraph", wrapped, None))
    flush_table()

    image_height = 2 * PADDING
    for block_type, block_data, _ in blocks:
        if block_type == "paragraph":
            image_height += len(block_data) * line_height + 6
        elif block_type == "spacer":
            image_height += block_data
        else:
            image_height += sum(row_height for _, row_height in _) + 14

    image_height = max(image_height, 2 * PADDING + line_height)
    image = Image.new("RGB", (IMAGE_WIDTH, image_height), "white")
    image_draw = ImageDraw.Draw(image)
    svg_elements = []
    y = PADDING
    for block_type, block_data, _ in blocks:
        if block_type == "paragraph":
            for line in block_data:
                image_draw.text((PADDING, y), line, font=font, fill="black")
                svg_elements.append(
                    f'<text x="{PADDING}" y="{y + FONT_SIZE}" font-family="Arial" '
                    f'font-size="{FONT_SIZE}" fill="black">{escape(line)}</text>'
                )
                y += line_height
            y += 6
        elif block_type == "spacer":
            y += block_data
        else:
            column_count = block_data
            column_width = content_width / column_count
            for row_number, (cells, row_height) in enumerate(_):
                for column_number, cell_lines in enumerate(cells):
                    left = PADDING + round(column_number * column_width)
                    right = PADDING + round((column_number + 1) * column_width)
                    image_draw.rectangle((left, y, right, y + row_height), outline="#555555", width=2)
                    svg_elements.append(
                        f'<rect x="{left}" y="{y}" width="{right - left}" height="{row_height}" '
                        'fill="white" stroke="#555555" stroke-width="2"/>'
                    )
                    selected_font = bold_font if row_number == 0 else font
                    for line_number, line in enumerate(cell_lines):
                        text_x = left + cell_padding
                        text_y = y + cell_padding + line_number * line_height
                        image_draw.text((text_x, text_y), line, font=selected_font, fill="black")
                        weight = ' font-weight="bold"' if row_number == 0 else ""
                        svg_elements.append(
                            f'<text x="{text_x}" y="{text_y + FONT_SIZE}" font-family="Arial" '
                            f'font-size="{FONT_SIZE}"{weight} fill="black">{escape(line)}</text>'
                        )
                y += row_height
            y += 14

    base_path = output_dir / f"zadanie_{task_number:03d}"
    png_path = base_path.with_suffix(".png")
    svg_path = base_path.with_suffix(".svg")
    image.save(png_path)

    svg_path.write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{IMAGE_WIDTH}" '
        f'height="{image_height}" viewBox="0 0 {IMAGE_WIDTH} {image_height}">'
        f'<rect width="100%" height="100%" fill="white"/>{"".join(svg_elements)}</svg>',
        encoding="utf-8",
    )
    return png_path, svg_path


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Generuje obrazy zadań z kolejnych stron pliku Word."
    )
    parser.add_argument("--input", type=Path, required=True, help="Plik Word .docx z zadaniami.")
    parser.add_argument("--image-output", type=Path, default=Path("texttofile"), help="Folder na obrazy zadań.")
    args = parser.parse_args()

    if not args.input.is_file():
        parser.error(f"Nie znaleziono pliku: {args.input}")

    try:
        pages = extract_pages(args.input, preserve_table_tabs=True)
        tasks = [parse_task(page, number) for number, page in enumerate(pages, start=1)]
    except Exception as exc:
        parser.error(f"Nie można odczytać zadań z pliku Word: {exc}")

    if not tasks:
        parser.error("Plik Word nie zawiera żadnych zadań.")

    failed_images = []
    for page_number, (prompt, _correct_answer) in enumerate(tasks, start=1):
        print(f"\n=== Zadanie ze strony {page_number}/{len(tasks)} ===", flush=True)
        try:
            png_path, svg_path = generate_task_images(prompt, args.image_output, page_number)
            print(f"Obrazy zadania: {png_path} oraz {svg_path}")
        except Exception as exc:
            failed_images.append(page_number)
            print(f"Nie udało się wygenerować obrazów: {exc}")

    if failed_images:
        print(f"\nGenerowanie obrazów nie powiodło się dla stron: {', '.join(map(str, failed_images))}")
    if failed_images:
        raise SystemExit(1)

    print(f"\nWygenerowano obrazy dla {len(tasks)} zadań.")
    print(f"Obrazy zapisano w: {args.image_output.resolve()}")


if __name__ == "__main__":
    main()
