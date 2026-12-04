#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Generator 15 grafów testowych: BFS, DFS, Dijkstra, sortowanie topologiczne,
maksymalny przepływ (Ford-Fulkerson/Edmonds-Karp) i MST (Kruskal).

Każdy graf ma 3 reprezentacje: PNG, listę krawędzi/listę sąsiedztwa,
macierz sąsiedztwa. Tworzy również graf.json oraz odpowiedź_wzorcowa.txt.

Grafy BFS/DFS/Dijkstra/MST są nieskierowane i spójne. Wagi tych grafów
pochodzą z odległości euklidesowych losowych punktów (ceil), więc spełniają
nierówność trójkąta.
Graf topologiczny jest DAG. Graf przepływowy jest skierowany, ma źródło 1,
ujście n i gwarantowaną ścieżkę źródło-ujście; pojemności są losowe.

Użycie:
    python generator_grafow_zestaw.py
    python generator_grafow_zestaw.py -n 8 -m 12 --seed 123
    python generator_grafow_zestaw.py -n 10 -m 15 -o zestaw

Matplotlib jest opcjonalny: bez niego tekstowe pliki nadal zostaną zapisane.
"""

import argparse
import json
import random
from pathlib import Path

from graph_algorithms import (
    TASKS,
    bfs,
    build_adjacency,
    connected_dag_edges,
    connected_undirected_edges,
    dijkstra,
    directed_flow_edges,
    dfs,
    edmonds_karp,
    graph_matrix,
    labels,
    make_points,
    make_weighted_edges,
    kruskal,
    topological_sort,
)


def write_graph_files(folder, n, points, edges, directed, kind, answer_text, description):
    folder.mkdir(parents=True, exist_ok=True)
    lab = labels(n)
    adj = build_adjacency(n, edges, directed=directed)
    matrix = graph_matrix(n, edges, directed=directed)

    # Krawędzie
    with (folder / "lista_krawedzi.txt").open("w", encoding="utf-8") as f:
        f.write(("Graf skierowany" if directed else "Graf nieskierowany") + "\n")
        has_values = kind in ("Dijkstra", "MST", "Przepływ")
        f.write("Krawędzie (u, v, wartość):\n" if has_values else "Krawędzie:\n")
        for u, v, x in edges:
            connector = "->" if directed else "--"
            f.write(f"{lab[u]} {connector} {lab[v]}" + (f" : {x}\n" if has_values else "\n"))

    # Lista sąsiedztwa
    with (folder / "lista_sasiedztwa.txt").open("w", encoding="utf-8") as f:
        has_values = kind in ("Dijkstra", "MST", "Przepływ")
        f.write("Lista sąsiedztwa (sąsiad: wartość):\n" if has_values else "Lista sąsiedztwa:\n")
        for u, ns in adj.items():
            rendered = ", ".join(f"{lab[v]}({x})" if has_values else lab[v] for v, x in ns)
            f.write(f"{lab[u]}: {rendered}\n")

    # Macierz
    with (folder / "macierz_sasiedztwa.txt").open("w", encoding="utf-8") as f:
        f.write("Wartość 0 oznacza brak krawędzi/łuku; dla grafu nieważonego 1 oznacza krawędź.\n")
        f.write("    " + " ".join(f"{lab[i]:>5}" for i in range(1, n + 1)) + "\n")
        for i, row in enumerate(matrix, 1):
            f.write(f"{lab[i]:>3} " + " ".join(f"{x:5}" for x in row) + "\n")

    payload = {
        "task_type": kind,
        "directed": directed,
        "vertices": [lab[i] for i in range(1, n + 1)],
        "edges": [{"from": lab[u], "to": lab[v], "value": x} for u, v, x in edges],
        "coordinates": {lab[k]: list(val) for k, val in points.items()},
    }
    (folder / "graf.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    (folder / "polecenie.txt").write_text(description + "\n", encoding="utf-8")
    (folder / "odpowiedz_wzorcowa.txt").write_text(answer_text + "\n", encoding="utf-8")
    save_png(folder / "graf.png", points, edges, directed, kind, lab)


def save_png(path, points, edges, directed, kind, lab):
    try:
        import matplotlib.pyplot as plt
    except ImportError:
        print("Brak matplotlib: pomijam PNG. Instalacja: python -m pip install matplotlib")
        return
    fig, ax = plt.subplots(figsize=(10, 7))
    for u, v, value in edges:
        x1, y1 = points[u]
        x2, y2 = points[v]
        if directed:
            ax.annotate("", xy=(x2, y2), xytext=(x1, y1),
                        arrowprops=dict(arrowstyle="->", linewidth=1.4, shrinkA=15, shrinkB=15),
                        zorder=1)
        else:
            ax.plot([x1, x2], [y1, y2], linewidth=1.4, zorder=1)
        mx, my = (x1 + x2) / 2, (y1 + y2) / 2
        value_label = f"{value}" if kind in ("Dijkstra", "MST", "Przepływ") else ""
        if value_label:
            ax.text(mx, my, value_label, fontsize=9,
                    bbox=dict(boxstyle="round,pad=0.15", facecolor="white", alpha=.85), zorder=2)
    ax.scatter([p[0] for p in points.values()], [p[1] for p in points.values()], s=500, zorder=3)
    for node, (x, y) in points.items():
        ax.annotate(lab[node], (x, y), ha="center", va="center", weight="bold", zorder=4)
    ax.set_aspect("equal", adjustable="datalim")
    ax.axis("off")
    fig.tight_layout()
    fig.savefig(path, dpi=220, bbox_inches="tight")
    plt.close(fig)


def create_one(task, index, n, m, rng):
    # Każdy graf ma własny seed i współrzędne, ale sekwencja jest powtarzalna przy --seed.
    points = make_points(n, rng)
    lab = labels(n)
    if task in ("BFS", "DFS", "Dijkstra", "MST"):
        pairs = connected_undirected_edges(n, m, rng)
        if task in ("BFS", "DFS"):
            edges = [(u, v, 1) for u, v in pairs]  # graf nieważony
        else:
            edges = make_weighted_edges(pairs, points)
        adj = build_adjacency(n, edges, directed=False)
        if task == "BFS":
            order = bfs(adj, 1)
            ans = "Kolejność BFS od A: " + " -> ".join(lab[v] for v in order)
            prompt = f"Przeprowadź BFS od wierzchołka A. Przy wyborze sąsiadów stosuj kolejność alfabetyczną. Podaj kolejność odwiedzania."
        elif task == "DFS":
            order = dfs(adj, 1)
            ans = "Kolejność DFS od A: " + " -> ".join(lab[v] for v in order)
            prompt = f"Przeprowadź DFS od wierzchołka A. Przy wyborze sąsiadów stosuj kolejność alfabetyczną. Podaj kolejność odwiedzania."
        elif task == "Dijkstra":
            target = n
            path, distance = dijkstra(adj, 1, target)
            ans = f"Najkrótsza ścieżka A -> {lab[target]}: " + " -> ".join(lab[v] for v in path) + f"\nDługość ścieżki: {distance}"
            prompt = f"Zastosuj algorytm Dijkstry od A do {lab[target]}. Podaj najkrótszą ścieżkę i jej długość."
        else:
            chosen, total = kruskal(n, edges)
            ans = "Krawędzie MST:\n" + "\n".join(f"{lab[u]} -- {lab[v]} ({w})" for u, v, w in chosen) + f"\nŁączna waga: {total}"
            prompt = "Wyznacz minimalne drzewo rozpinające algorytmem Kruskala. Podaj wybrane krawędzie i łączną wagę."
        directed = False
    elif task == "Topologiczne":
        pairs, topo_order = connected_dag_edges(n, m, rng)
        edges = [(u, v, 1) for u, v in pairs]  # graf DAG nieważony
        adj = build_adjacency(n, edges, directed=True)
        order = topological_sort(adj, n)
        ans = "Porządek topologiczny (reguła: najmniejs alfabetycznie dostępny): " + " -> ".join(lab[v] for v in order)
        prompt = "Wykonaj sortowanie topologiczne. Jeśli dostępnych jest kilka wierzchołków o stopniu wejściowym 0, wybieraj najmniejszy alfabetycznie. Podaj kolejność."
        directed = True
    elif task == "Przepływ":
        pairs = directed_flow_edges(n, m, rng)
        edges = [(u, v, rng.randint(1, 20)) for u, v in pairs]
        adj = build_adjacency(n, edges, directed=True)
        flow, augmentations = edmonds_karp(n, edges, 1, n)
        ans = f"Maksymalny przepływ ze źródła A do ujścia {lab[n]}: {flow}\nŚcieżki powiększające (jedno poprawne wykonanie Edmondsa-Karpa):\n" + "\n".join(
            " -> ".join(lab[v] for v in path) + f" (przyrost {inc})" for path, inc in augmentations
        )
        prompt = f"Wyznacz wartość maksymalnego przepływu ze źródła A do ujścia {lab[n]}. Podaj wartość maksymalnego przepływu."
        directed = True
    else:
        raise ValueError("Nieznany typ zadania")

    if task in ("Dijkstra", "MST"):
        representation_note = "Wartości krawędzi są dodatnimi wagami."
    elif task == "Przepływ":
        representation_note = "Wartości łuków są pojemnościami przepływu."
    else:
        representation_note = "Graf jest nieważony; krawędzie/łuki nie mają wartości liczbowych."
    max_edges = n * (n - 1) if directed else n * (n - 1) // 2
    density = len(edges) / max_edges
    desc = (
        f"{prompt}\nGraf ma {n} wierzchołków i {len(edges)} krawędzi/łuków "
        f"(gęstość {density:.1%}). {representation_note}"
    )
    return points, edges, directed, ans, desc


def parse_csv_ints(value):
    try:
        return [int(item.strip()) for item in value.split(",") if item.strip()]
    except ValueError as exc:
        raise argparse.ArgumentTypeError("Podaj liczby całkowite oddzielone przecinkami.") from exc


def parse_csv_floats(value):
    try:
        return [float(item.strip()) for item in value.split(",") if item.strip()]
    except ValueError as exc:
        raise argparse.ArgumentTypeError("Podaj liczby oddzielone przecinkami.") from exc


def main():
    parser = argparse.ArgumentParser(description="Generuje grafy testowe dla BFS, DFS, Dijkstry, sortowania topologicznego, przepływu i MST.")
    parser.add_argument("-n", "--vertices", type=int, default=8, help="Liczba wierzchołków (domyślnie 8)")
    parser.add_argument("-m", "--edges", type=int, default=12, help="Liczba krawędzi/łuków (domyślnie 12)")
    parser.add_argument(
        "--vertex-sizes",
        type=parse_csv_ints,
        help="Lista rozmiarów grafów, np. 5,8,12 (wymaga --densities)",
    )
    parser.add_argument(
        "--densities",
        type=parse_csv_floats,
        help="Lista gęstości od 0 do 1, np. 0.2,0.5,0.8 (wymaga --vertex-sizes)",
    )
    parser.add_argument("--seed", type=int, default=None, help="Seed generatora, umożliwia odtworzenie zestawu")
    parser.add_argument("-o", "--output", default="zestaw_grafow", help="Folder wyjściowy")
    parser.add_argument("--count", type=int, default=3, help="Powtórzenia każdego typu/rozmiaru/gęstości (domyślnie 3)")
    args = parser.parse_args()
    if bool(args.vertex_sizes) != bool(args.densities):
        parser.error("--vertex-sizes i --densities należy podać razem.")
    if args.vertex_sizes:
        if any(n < 2 for n in args.vertex_sizes):
            parser.error("Każdy rozmiar grafu musi wynosić co najmniej 2.")
        if len(set(args.vertex_sizes)) != len(args.vertex_sizes):
            parser.error("Lista rozmiarów grafów nie może zawierać duplikatów.")
        if any(not 0 <= density <= 1 for density in args.densities):
            parser.error("Każda gęstość musi należeć do zakresu 0..1.")
        density_tags = [f"{density:.3f}" for density in args.densities]
        if len(set(density_tags)) != len(density_tags):
            parser.error("Gęstości muszą być różne z dokładnością do trzech miejsc.")
    elif args.vertices < 2:
        parser.error("Liczba wierzchołków musi być >= 2.")
    if args.count < 1:
        parser.error("Liczba powtórzeń musi być >= 1.")
    rng = random.Random(args.seed)
    root = Path(args.output)
    root.mkdir(parents=True, exist_ok=True)
    summary = []
    sizes = args.vertex_sizes or [args.vertices]
    densities = args.densities or []

    for n in sizes:
        max_undirected = n * (n - 1) // 2
        max_directed = n * (n - 1)
        if densities:
            scenarios = [
                (density, max(n - 1, round(density * max_undirected)),
                 max(n - 1, round(density * max_directed)))
                for density in densities
            ]
        else:
            if not n - 1 <= args.edges <= max_directed:
                parser.error(f"Dla n={n} liczba krawędzi musi być w zakresie {n-1}..{max_directed}.")
            scenarios = [(None, args.edges, args.edges)]

        for density, undirected_m, directed_m in scenarios:
            if undirected_m > max_undirected:
                parser.error(f"Gęstość daje za dużo krawędzi dla grafu nieskierowanego przy n={n}.")
            for task in TASKS:
                m = directed_m if task == "Przepływ" else undirected_m
                maxm = max_directed if task == "Przepływ" else max_undirected
                if m > maxm:
                    parser.error(f"Gęstość daje za dużo krawędzi dla {task} przy n={n}.")
                for i in range(1, args.count + 1):
                    if density is None:
                        folder = root / task / f"graf_{i:02d}"
                    else:
                        density_tag = f"{density:.3f}".replace(".", "p")
                        folder = root / task / f"n{n}_gestosc_{density_tag}" / f"graf_{i:02d}"
                    points, edges, directed, answer, prompt = create_one(task, i, n, m, rng)
                    write_graph_files(folder, n, points, edges, directed, task, answer, prompt)
                    actual_density = len(edges) / maxm
                    summary.append({
                        "typ": task,
                        "graf": i,
                        "wierzcholki": n,
                        "krawedzie": len(edges),
                        "gestosc": actual_density,
                        "gestosc_zadana": density,
                        "skierowany": directed,
                        "folder": str(folder.relative_to(root)),
                    })
                    print(
                        f"Utworzono {task} (n={n}, m={len(edges)}, "
                        f"gęstość={actual_density:.1%})"
                    )
    (root / "spis_grafow.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nGotowe: {len(summary)} grafów w {root.resolve()}")
    print("Jeśli PNG nie powstały, zainstaluj matplotlib: python -m pip install matplotlib")


if __name__ == "__main__":
    main()
