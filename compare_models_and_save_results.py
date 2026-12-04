import argparse
import base64
import mimetypes
import os
from pathlib import Path

from dotenv import load_dotenv
from litellm import completion
import mysql.connector
from mysql.connector import Error as MySQLError

load_dotenv(override=True)

MODELS = [
    "openrouter/openai/gpt-5.2",
    "openrouter/deepseek/deepseek-v4-flash-vision-exp",
    "openrouter/google/gemini-3.8-flash",
    "openrouter/anthropic/claude-sonnet-5-5",
]


def api_key_environment_variable(model: str) -> str | None:
    if model.startswith("openrouter/"):
        return "OPENROUTER_API_KEY"
    if model.startswith("gemini/"):
        return "GEMINI_API_KEY"
    return None


def mysql_connection_config() -> dict[str, object]:
    required = ("MYSQL_USER", "MYSQL_PASSWORD", "MYSQL_DATABASE")
    missing = [name for name in required if not os.getenv(name)]
    if missing:
        raise ValueError(
            "Brak konfiguracji MySQL: "
            + ", ".join(missing)
            + ". Ustaw te zmienne w pliku .env."
        )

    try:
        port = int(os.getenv("MYSQL_PORT", "3307"))
    except ValueError as exc:
        raise ValueError("MYSQL_PORT musi być liczbą całkowitą.") from exc

    return {
        "host": os.getenv("MYSQL_HOST", "127.0.0.1"),
        "port": port,
        "user": os.environ["MYSQL_USER"],
        "password": os.environ["MYSQL_PASSWORD"],
        "database": os.environ["MYSQL_DATABASE"],
        "charset": "utf8mb4",
        "connection_timeout": 10,
    }


def initialize_results_database() -> None:
    connection = mysql.connector.connect(**mysql_connection_config())
    try:
        cursor = connection.cursor()
        try:
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS model_results (
                    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
                    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    model VARCHAR(255) NOT NULL,
                    prompt LONGTEXT NOT NULL,
                    model_response LONGTEXT NOT NULL,
                    correct_answer LONGTEXT NOT NULL
                ) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci
                """
            )
            connection.commit()
        finally:
            cursor.close()
    finally:
        connection.close()


def save_result_to_mysql(row: tuple[str, str, str, str]) -> None:
    connection = mysql.connector.connect(**mysql_connection_config())
    try:
        cursor = connection.cursor()
        try:
            cursor.execute(
                """
                INSERT INTO model_results
                    (model, prompt, model_response, correct_answer)
                VALUES (%s, %s, %s, %s)
                """,
                row,
            )
            connection.commit()
        except MySQLError:
            connection.rollback()
            raise
        finally:
            cursor.close()
    finally:
        connection.close()


def image_data_url(path: Path) -> str:
    mime_type, _ = mimetypes.guess_type(path.name)
    if mime_type is None or not mime_type.startswith("image/"):
        raise ValueError(f"Nie można ustalić typu obrazu dla pliku: {path}")

    encoded_image = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:{mime_type};base64,{encoded_image}"


def main() -> None:
    parser = argparse.ArgumentParser(description="Porównaj odpowiedzi modeli i zapisz wyniki w MySQL.")
    parser.add_argument("--prompt", default="witaj opisz swoją nazwę z jakiej jestes firmy i swoje mocne i slabe strony", help="Treść zadania wysyłana do każdego modelu.")
    parser.add_argument("--image", type=Path, help="Obraz zadania wysyłany zamiast jego tekstowej treści.")
    parser.add_argument("--correct-answer", default="", help="Opcjonalna prawidłowa odpowiedź do zapisania w tabeli.")
    args = parser.parse_args()

    image_url = None
    if args.image:
        if not args.image.is_file():
            parser.error(f"Nie znaleziono obrazu: {args.image}")
        try:
            image_url = image_data_url(args.image)
        except (OSError, ValueError) as exc:
            parser.error(f"Nie można odczytać obrazu: {exc}")

    try:
        initialize_results_database()
    except (MySQLError, ValueError) as exc:
        parser.error(f"Nie można przygotować bazy MySQL: {exc}")

    database = os.environ["MYSQL_DATABASE"]
    saved_results = 0
    for model in MODELS:
        print(f"\n--- {model} ---")
        key_variable = api_key_environment_variable(model)
        api_key = os.getenv(key_variable) if key_variable else None

        if key_variable and not api_key:
            answer = f"Błąd: brak {key_variable}. Ustaw ten klucz w pliku .env lub w zmiennej środowiskowej."
            print(answer)
        else:
            try:
                user_content = args.prompt
                if image_url:
                    user_content = [
                        {
                            "type": "text",
                            "text": f"{args.prompt}\nOdpowiedz po polsku, korzystając z załączonego obrazu.",
                        },
                        {"type": "image_url", "image_url": {"url": image_url}},
                    ]
                completion_kwargs = {
                    "model": model,
                    "messages": [{"role": "user", "content": user_content}],
                }
                if api_key:
                    completion_kwargs["api_key"] = api_key
                response = completion(**completion_kwargs)
                answer = response.choices[0].message.content or ""
                print(answer)
            except Exception as exc:
                answer = f"Błąd: {exc}"
                print(answer)

        try:
            save_result_to_mysql((model, args.prompt, answer, args.correct_answer))
        except (MySQLError, ValueError) as exc:
            parser.error(f"Nie udało się zapisać wyniku do MySQL: {exc}")
        saved_results += 1

    print(f"\nZapisano {saved_results} wyników w MySQL: {database}.model_results")


if __name__ == "__main__":
    main()
