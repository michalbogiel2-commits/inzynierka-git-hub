from pathlib import Path
from xml.sax.saxutils import escape

from PIL import Image, ImageDraw, ImageFont


FONT_SIZE = 28
IMAGE_WIDTH = 1000
PADDING = 50
LINE_SPACING = 15


def generate_task_images(
    task_text: str,
    output_dir: Path,
    task_number: int,
) -> tuple[Path, Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    font_path = Path("C:/Windows/Fonts/arial.ttf")
    font = (
        ImageFont.truetype(str(font_path), FONT_SIZE)
        if font_path.exists()
        else ImageFont.load_default()
    )

    canvas = Image.new("RGB", (1, 1), "white")
    draw = ImageDraw.Draw(canvas)
    lines = []
    max_text_width = IMAGE_WIDTH - 2 * PADDING

    for paragraph in task_text.splitlines():
        if not paragraph.strip():
            lines.append("")
            continue

        current_line = ""
        for word in paragraph.split():
            candidate = f"{current_line} {word}".strip()
            if draw.textbbox((0, 0), candidate, font=font)[2] <= max_text_width:
                current_line = candidate
            else:
                if current_line:
                    lines.append(current_line)
                current_line = word
        if current_line:
            lines.append(current_line)

    line_height = FONT_SIZE + LINE_SPACING
    image_height = max(
        2 * PADDING + len(lines) * line_height,
        2 * PADDING + line_height,
    )
    image = Image.new("RGB", (IMAGE_WIDTH, image_height), "white")
    image_draw = ImageDraw.Draw(image)
    for line_number, line in enumerate(lines):
        image_draw.text(
            (PADDING, PADDING + line_number * line_height),
            line,
            font=font,
            fill="black",
        )

    base_path = output_dir / f"zadanie_{task_number:03d}"
    png_path = base_path.with_suffix(".png")
    svg_path = base_path.with_suffix(".svg")
    image.save(png_path)

    svg_text = []
    for line_number, line in enumerate(lines):
        if line:
            y = PADDING + FONT_SIZE + line_number * line_height
            svg_text.append(
                f'<text x="{PADDING}" y="{y}" font-family="Arial" '
                f'font-size="{FONT_SIZE}" fill="black">{escape(line)}</text>'
            )

    svg_path.write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{IMAGE_WIDTH}" '
        f'height="{image_height}" viewBox="0 0 {IMAGE_WIDTH} {image_height}">'
        f'<rect width="100%" height="100%" fill="white"/>{"".join(svg_text)}</svg>',
        encoding="utf-8",
    )
    return png_path, svg_path
