import argparse
import os

from dotenv import load_dotenv
from litellm import completion

load_dotenv(override=True)
MODELS = [
    "openrouter/openai/gpt-5.2",
    "openrouter/deepseek/deepseek-chat-v3.1",
    "openrouter/google/gemma-4-26b-a4b-it:free ",
    "openrouter/anthropic/claude-sonnet-5-5",
]

def main():
    parser = argparse.ArgumentParser(description="Czat LiteLLM przez OpenRouter")
    parser.add_argument("--prompt", default="witaj opisz swoją nazwę z jakiej jestes firmy i swoje mocne i slabe strony ", help="Wiadomość wysyłana do modelu.")
    args = parser.parse_args()

    api_key = os.getenv("OPENROUTER_API_KEY")
    if not api_key:
        parser.error("Brak OPENROUTER_API_KEY. Ustaw go w pliku .env lub w zmiennej środowiskowej.")

    failed_models = []
    for model in MODELS:
        print(f"\n--- {model} ---")
        try:
            response = completion(
                model=model,
                messages=[{"role": "user", "content": args.prompt}],
                api_key=api_key,
            )
            print(response.choices[0].message.content)
        except Exception as exc:
            failed_models.append(model)
            print(f"Błąd połączenia z modelem {model}: {exc}")

    if failed_models:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
