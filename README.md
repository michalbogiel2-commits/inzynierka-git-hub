# Projekt — testowanie modeli językowych

Zestaw skryptów w Pythonie do porównywania modeli, odczytywania zadań z dokumentów Word/ODT, generowania testowych grafów i zapisywania wyników. Skrypty należy uruchamiać z katalogu projektu.

## Wymagania i instalacja

- Python 3.10 lub nowszy
- Docker Desktop z Docker Compose — tylko jeśli wyniki mają być zapisywane do lokalnego MySQL
- Klucz API do dostawcy modeli, zwykle OpenRouter

W PowerShell:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Edytuj `.env` i wpisz własny `OPENROUTER_API_KEY`. Nie udostępniaj ani nie zapisuj prawdziwych kluczy w repozytorium.

Skrypty korzystające z MySQL wymagają także ustawienia `MYSQL_USER`, `MYSQL_PASSWORD` i `MYSQL_DATABASE`. Aby uruchomić bazę z pliku `compose.yaml`, ustaw również `MYSQL_ROOT_PASSWORD`, a potem wykonaj:

```powershell
docker compose up -d --wait
```

Baza jest wystawiona na porcie `3307` domyślnie. Zatrzymanie kontenera bez usuwania danych:

```powershell
docker compose down
```

Generator grafów zapisuje tekstowe reprezentacje bez dodatkowych pakietów. Do tworzenia plików PNG potrzebny jest opcjonalny Matplotlib:

```powershell
python -m pip install matplotlib
```

## Pliki i moduły

### Skrypty uruchamiane bezpośrednio

| Plik | Przeznaczenie |
|---|---|
| `compare_models_and_save_results.py` | Wysyła prompt tekstowy lub obraz do modeli i zapisuje odpowiedzi w tabeli `model_results` w MySQL. |
| `run_batch_document_tests.py` | Odczytuje zadania z DOCX, wysyła je do wielu modeli i zapisuje wyniki w pliku XLSX. |
| `render_document_tasks_as_images.py` | Odczytuje zadania z DOCX i zapisuje dla każdego PNG oraz SVG. Nie wysyła zadań do modeli. |
| `generate_graph_test_suite.py` | Generuje zestaw zadań grafowych, reprezentacje tekstowe, odpowiedzi wzorcowe i — jeśli dostępny jest Matplotlib — obrazy PNG. |
| `run_document_and_graph_tests.py` | Wysyła zadania z DOCX albo wygenerowane grafy do `compare_models_and_save_results.py`. |
| `run_arithmetic_variant_tests.py` | Odczytuje tabele wariantów z ODT/DOCX i uruchamia każdy wariant przez `compare_models_and_save_results.py`. |

### Moduły pomocnicze

Nie uruchamia się ich bezpośrednio:

| Plik | Zawartość |
|---|---|
| `document_tasks.py` | Wspólne odczytywanie stron i parsowanie zadań z DOCX. |
| `task_images.py` | Generowanie obrazów PNG/SVG z tekstu zadania; używane przez skrypty dokumentowe. |
| `graph_test_runner.py` | Odczyt zestawu grafów i uruchamianie ich reprezentacji przez `compare_models_and_save_results.py`. |
| `graph_algorithms.py` | Algorytmy i funkcje pomocnicze używane przez generator grafów. |
| `batch_document_data.py` | Ekstrakcja tekstu i parsowanie sekcji zadań w skrypcie wsadowym. |
| `batch_results.py` | Zapis wyników wsadowych do arkusza XLSX. |

### Konfiguracja i pozostałe pliki

- `requirements.txt` — wymagane pakiety Pythona.
- `.env.example` — szablon konfiguracji kluczy API oraz połączenia MySQL; skopiuj go do lokalnego `.env`.
- `compose.yaml` — konfiguracja kontenera MySQL.
- `.gitignore` — pliki wykluczane z repozytorium.
- `README.md` — niniejsza instrukcja.

## Uruchamianie skryptów

### Porównanie modeli dla tekstu

Wymaga `OPENROUTER_API_KEY` w `.env`:



Lista modeli jest ustawiona w `compare_text_models.py`.

### Wysłanie promptu lub obrazu i zapis do MySQL

Najpierw skonfiguruj MySQL i uruchom go przez Docker Compose albo zapewnij dostępny serwer zgodny z ustawieniami w `.env`.

```powershell
python compare_models_and_save_results.py --prompt "Opisz ten przykład."
python compare_models_and_save_results.py --image ".\texttofile\zadanie_001.png" --prompt "Rozwiąż zadanie z obrazu."
```

Opcjonalnie można podać prawidłową odpowiedź, która zostanie zapisana razem z wynikiem:

```powershell
python compare_models_and_save_results.py --prompt "Ile to 2+2?" --correct-answer "4"
```

Skrypt tworzy tabelę `model_results`, jeśli jeszcze nie istnieje.


### Generowanie obrazów zadań z DOCX

Każda strona dokumentu powinna zawierać zadanie, a odpowiedź wzorcowa powinna zaczynać się od `odp:`. Przykładowe użycie:

```powershell
python render_document_tasks_as_images.py --input ".\zadania.docx"
python render_document_tasks_as_images.py --input ".\zadania.docx" --image-output ".\obrazy"
```

Domyślny katalog wynikowy to `texttofile`.

### Generowanie zestawu grafów

Domyślne ustawienia to 8 wierzchołków, 12 krawędzi/łuków i 3 grafy każdego typu:

```powershell
python generate_graph_test_suite.py --output ".\zestaw_grafow" --seed 123
```

Można ustawić rozmiar, liczbę krawędzi i liczbę powtórzeń:

```powershell
python generate_graph_test_suite.py --vertices 8 --edges 12 --count 1 --seed 123 --output ".\zestaw_grafow"
```

Można też podać kilka rozmiarów i gęstości jednocześnie:

```powershell
python generate_graph_test_suite.py --vertex-sizes 5,8,12 --densities 0.2,0.5,0.8 --count 1 --seed 123 --output ".\zestaw_grafow"
```

Generator obsługuje BFS, DFS, Dijkstrę, sortowanie topologiczne, maksymalny przepływ i MST. Tworzy `spis_grafow.json` oraz osobne katalogi z reprezentacjami i odpowiedziami.

### Testowanie zadań i grafów przez `compare_models_and_save_results.py`

`run_document_and_graph_tests.py` obsługuje jeden z dwóch trybów:

```powershell
python run_document_and_graph_tests.py --input ".\zadania.docx"
python run_document_and_graph_tests.py --graphs ".\zestaw_grafow"
python run_document_and_graph_tests.py --graphs ".\zestaw_grafow" --vertices 10
```

Przy zadaniach z DOCX można zmienić katalog obrazów przez `--image-output`. Tryb grafów korzysta z `spis_grafow.json` utworzonego przez generator.

Skrypty uruchamiają `compare_models_and_save_results.py` z argumentami `--prompt`, `--image` i `--correct-answer`, a ten zapisuje odpowiedzi do MySQL.

### Warianty arytmetyczne z ODT/DOCX

Dokument powinien zawierać treść zadania przed tabelą wariantów. Tabela musi zawierać kolumny z nazwą przypadku (`Przypadek`), danymi wejściowymi oraz odpowiedzią (`Wynik`).

```powershell
python run_arithmetic_variant_tests.py --input ".\warianty.odt" --start 1
python run_arithmetic_variant_tests.py --input ".\warianty.docx" --start 10 --image-output ".\obrazy_wariantow"
```

Domyślny plik wejściowy to `warianty arytmetyki.odt`, a domyślna wartość `--start` to 48. Dokumentu domyślnego nie ma w aktualnym katalogu projektu, więc wskaż własny przez `--input`.

## Pomoc i diagnostyka

Opcje konkretnego skryptu można sprawdzić przez:

```powershell
python generate_graph_test_suite.py --help
python run_batch_document_tests.py --help
python run_document_and_graph_tests.py --help
```