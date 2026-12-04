import argparse
import os
from pathlib import Path

from dotenv import load_dotenv
from litellm import completion

from batch_document_data import extract_document_text, parse_tasks
from batch_results import save_results

load_dotenv(override=True)

MODELS = [
    "openrouter/openai/gpt-5.2",
    "openrouter/deepseek/deepseek-chat-v3.1",
    "openrouter/google/gemini-3.8-flash",
    "openrouter/anthropic/claude-sonnet-5-5",
]


def api_key_environment_variable(model: str) -> str | None:
    if model.startswith("openrouter/"):
        return "OPENROUTER_API_KEY"
    if model.startswith("gemini/"):
        return "GEMINI_API_KEY"
    return None


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Czyta zadania i odpowiedzi z pliku Word i wysyła je do modeli."
    )
    parser.add_argument(
        "--input",
        type=Path,
        default=Path(__file__).with_name("bladpl.docx"),
        help="Plik Word .docx z zadaniami (domyślnie bladpl.docx).",
    )
    parser.add_argument(
        "--output", type=Path,
        default=Path("zadaniazbledem.xlsx"),
        help="Plik Excel z wynikami (domyślnie wyniki_masowe.xlsx).",
    )
    parser.add_argument(
        "--start",
        type=int,
        default=1,
        help="Numer pierwszego zadania do uruchomienia (1-based, domyślnie 1).",
    )
    parser.add_argument(
        "--count",
        type=int,
        default=None,
        help="Liczba zadań do uruchomienia. Użyj razem z --start, np. --start 66 --count 15.",
    )
    parser.add_argument(
        "--last",
        type=int,
        default=None,
        help="Uruchom ostatnie N zadań, np. --last 15.",
    )
    args = parser.parse_args()
    if not args.input.is_file():
        parser.error(f"Nie znaleziono pliku: {args.input}")
    try:
        tasks, skipped_sections = parse_tasks(extract_document_text(args.input))
    except Exception as exc:
        parser.error(f"Nie można odczytać zadań z pliku Word: {exc}")
    if args.last is not None and args.count is not None:
        parser.error("Nie można używać --last i --count jednocześnie.")
    if args.last is not None:
        start = max(1, len(tasks) - args.last + 1)
        count = min(args.last, len(tasks) - start + 1)
    elif args.count is not None:
        if args.count <= 0:
            parser.error("Liczba zadań musi być większa od zera.")
        start = args.start
        count = args.count
    else:
        start = args.start
        count = len(tasks) - start + 1

    if start < 1 or start > len(tasks):
        parser.error(f"--start musi być w zakresie 1..{len(tasks)}.")

    end = min(start + count - 1, len(tasks))
    selected_tasks = tasks[start - 1 : end]
    if not selected_tasks:
        parser.error("Brak zadań do uruchomienia dla podanego zakresu.")

    if skipped_sections:
        print(
            f"Pominięto {skipped_sections} sekcji z niekompletną treścią lub odpowiedzią.",
            flush=True,
        )
    print(
        f"Uruchamianie zadań {start}-{end} z {len(tasks)} (łącznie {len(selected_tasks)} zadań).",
        flush=True,
    )
    rows = []
    failed_models = []
    for task_number, (prompt, correct_answer) in enumerate(selected_tasks, start=start):
        for model in MODELS:
            print(f"\n--- Zadanie {task_number}/{len(tasks)} | {model} ---", flush=True)
            try:
                response = completion(
                    model=model,
                    messages=[{"role": "user", "content": prompt}],
                    api_key=os.getenv(api_key_environment_variable(model)),
                )
                answer = response.choices[0].message.content or ""
                print(answer)
            except Exception as exc:
                answer = f"Błąd: {exc}"
                failed_models.append((task_number, model))
                print(answer)

            rows.append([task_number, model, prompt, answer, correct_answer])

    try:
        save_results(args.output, rows)
    except Exception as exc:
        parser.error(f"Nie udało się zapisać pliku Excel: {exc}")

    print(f"\nZapisano wyniki do: {args.output.resolve()}")
    if failed_models:
        print(f"Nieudane wywołania modeli: {len(failed_models)}.")
        raise SystemExit(1)


if __name__ == "__main__":
    main()
