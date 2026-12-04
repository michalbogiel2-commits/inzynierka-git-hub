import json
import subprocess
import sys
from pathlib import Path


def graph_folder_from_summary(graph_root: Path, folder_value: str) -> Path:
    folder = Path(folder_value)
    if folder.is_absolute():
        return folder
    candidates = [folder, graph_root / folder]
    if folder.parts and folder.parts[0] == graph_root.name:
        candidates.append(graph_root.parent / folder)
    for candidate in candidates:
        if candidate.is_dir():
            return candidate
    return graph_root / folder


def process_graph_set(
    graph_root: Path,
    runner_path: Path,
    vertices: int | None = None,
) -> list[str]:
    summary_path = graph_root / "spis_grafow.json"
    if not summary_path.is_file():
        raise FileNotFoundError(f"Nie znaleziono spisu grafów: {summary_path}")

    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    if not isinstance(summary, list) or not summary:
        raise ValueError(f"Spis grafów jest pusty lub ma nieprawidłowy format: {summary_path}")
    if any(not isinstance(graph, dict) for graph in summary):
        raise ValueError(f"Spis grafów zawiera nieprawidłowy wpis: {summary_path}")

    selected_graphs = [
        graph
        for graph in summary
        if graph.get("graf") in (1, "1")
        and (vertices is None or graph.get("wierzcholki") == vertices)
    ]
    if not selected_graphs:
        size_note = f" dla n={vertices}" if vertices is not None else ""
        raise ValueError(f"Spis nie zawiera grafu_01{size_note}: {summary_path}")

    failed_graphs = []
    total_requests = len(selected_graphs) * 3
    for graph_number, graph in enumerate(selected_graphs, start=1):
        graph_id = f"{graph.get('typ', 'graf')}/graf_01"
        try:
            folder = graph_folder_from_summary(graph_root, graph["folder"])
            prompt = (folder / "polecenie.txt").read_text(encoding="utf-8").strip()
            correct_answer = (folder / "odpowiedz_wzorcowa.txt").read_text(encoding="utf-8").strip()
            image_path = folder / "graf.png"
            adjacency_path = folder / "lista_sasiedztwa.txt"
            matrix_path = folder / "macierz_sasiedztwa.txt"
            if not prompt or not correct_answer:
                raise ValueError("Brak polecenia lub odpowiedzi wzorcowej.")
        except (KeyError, OSError, ValueError) as exc:
            print(f"Nie można przygotować {graph_id}: {exc}")
            failed_graphs.append(graph_id)
            continue

        try:
            adjacency_list = adjacency_path.read_text(encoding="utf-8").strip()
            adjacency_matrix = matrix_path.read_text(encoding="utf-8").strip()
        except OSError as exc:
            print(f"Nie można odczytać reprezentacji {graph_id}: {exc}")
            failed_graphs.append(graph_id)
            continue

        scenario = folder.parent.name
        if scenario != graph.get("typ"):
            graph_id = f"{graph_id} ({scenario})"
        print(
            f"\n=== Graf {graph_id} ({graph.get('wierzcholki', '?')} wierzchołków, "
            f"{graph.get('krawedzie', '?')} krawędzi) ===",
            flush=True,
        )
        representations = [
            ("graf", f"[Reprezentacja grafu: rysunek]\n{prompt}", image_path),
            (
                "lista sąsiedztwa",
                f"{prompt}\n\nReprezentacja grafu — lista sąsiedztwa:\n{adjacency_list}",
                None,
            ),
            (
                "macierz sąsiedztwa",
                f"{prompt}\n\nReprezentacja grafu — macierz sąsiedztwa:\n{adjacency_matrix}",
                None,
            ),
        ]
        for representation_number, (
            representation_name,
            representation_prompt,
            image,
        ) in enumerate(representations, start=1):
            if image is not None and not image.is_file():
                print(f"Nie znaleziono obrazu dla {graph_id}: {image}")
                failed_graphs.append(f"{graph_id}/{representation_name}")
                continue

            request_number = (graph_number - 1) * len(representations) + representation_number
            print(
                f"Wysyłam [{request_number}/{total_requests}]: "
                f"{graph_id} — {representation_name}",
                flush=True,
            )
            command = [
                sys.executable,
                str(runner_path),
                "--prompt",
                representation_prompt,
                "--correct-answer",
                correct_answer,
            ]
            if image is not None:
                command.extend(["--image", str(image.resolve())])
            result = subprocess.run(command, check=False)
            if result.returncode != 0:
                failed_graphs.append(f"{graph_id}/{representation_name}")
    return failed_graphs
