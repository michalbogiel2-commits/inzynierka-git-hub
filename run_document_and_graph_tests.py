import argparse
import subprocess
import sys
from pathlib import Path

from document_tasks import extract_pages, parse_task
from graph_test_runner import process_graph_set
from task_images import generate_task_images


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Wysyła zadania z dokumentu Word lub zestawu grafów do modeli "
            "przez compare_models_and_save_results.py."
        )
    )
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--input", type=Path, help="Plik Word .docx z zadaniami.")
    source.add_argument("--graphs", type=Path, help="Folder zestawu wygenerowanego przez grafgen.py.")
    parser.add_argument(
        "--vertices",
        type=int,
        help="Ogranicz test grafów do wskazanej liczby wierzchołków, np. --vertices 10.",
    )
    parser.add_argument("--image-output", type=Path, default=Path("texttofile"), help="Folder na obrazy zadań.")
    args = parser.parse_args()

    runner_path = Path(__file__).with_name("compare_models_and_save_results.py")
    if not runner_path.is_file():
        parser.error(f"Nie znaleziono pliku compare_models_and_save_results.py: {runner_path}")

    if args.graphs:
        if not args.graphs.is_dir():
            parser.error(f"Nie znaleziono folderu zestawu grafów: {args.graphs}")
        if args.vertices is not None and args.vertices < 2:
            parser.error("Liczba wierzchołków musi być >= 2.")
        try:
            failed_graphs = process_graph_set(args.graphs, runner_path, args.vertices)
        except (OSError, ValueError) as exc:
            parser.error(f"Nie można odczytać zestawu grafów: {exc}")
        if failed_graphs:
            print(f"\nNie udało się przetworzyć grafów: {', '.join(failed_graphs)}")
            raise SystemExit(1)
        print(f"\nPrzetworzono grafy ze spisu: {args.graphs / 'spis_grafow.json'}")
        print("Wyniki zapisano w bazie MySQL.")
        return

    if args.vertices is not None:
        parser.error("--vertices można użyć tylko razem z --graphs.")

    if not args.input.is_file():
        parser.error(f"Nie znaleziono pliku: {args.input}")

    try:
        pages = extract_pages(args.input)
        tasks = [parse_task(page, number) for number, page in enumerate(pages, start=1)]
    except Exception as exc:
        parser.error(f"Nie można odczytać zadań z pliku Word: {exc}")

    if not tasks:
        parser.error("Plik Word nie zawiera żadnych zadań.")

    failed_pages = []
    failed_images = []
    for page_number, (prompt, correct_answer) in enumerate(tasks, start=1):
        print(f"\n=== Zadanie ze strony {page_number}/{len(tasks)} ===", flush=True)
        try:
            png_path, svg_path = generate_task_images(prompt, args.image_output, page_number)
            print(f"Obrazy zadania: {png_path} oraz {svg_path}")
        except Exception as exc:
            failed_images.append(page_number)
            print(f"Nie udało się wygenerować obrazów: {exc}")
            continue

        result = subprocess.run(
            [
                sys.executable,
                str(runner_path),
                "--prompt",
                prompt,
                "--image",
                str(png_path),
                "--correct-answer",
                correct_answer,
            ],
            check=False,
        )
        if result.returncode != 0:
            failed_pages.append(page_number)

    if failed_pages:
        print(
            "\ncompare_models_and_save_results.py zakończył się błędem "
            f"dla stron: {', '.join(map(str, failed_pages))}"
        )
    if failed_images:
        print(f"\nGenerowanie obrazów nie powiodło się dla stron: {', '.join(map(str, failed_images))}")
    if failed_pages or failed_images:
        raise SystemExit(1)

    print(f"\nPrzetworzono {len(tasks)} zadań.")
    print("Wyniki zapisano w bazie MySQL.")
    print(f"Obrazy zapisano w: {args.image_output.resolve()}")


if __name__ == "__main__":
    main()
