import math
from collections import deque


TASKS = ["BFS", "DFS", "Dijkstra", "Topologiczne", "Przepływ", "MST"]


def label(v):
    s = ""
    while v:
        v, rem = divmod(v - 1, 26)
        s = chr(65 + rem) + s
    return s


def labels(n):
    return {i: label(i) for i in range(1, n + 1)}


def make_points(n, rng, limit=1000):
    points, used = {}, set()
    for v in range(1, n + 1):
        while True:
            point = (rng.randint(0, limit), rng.randint(0, limit))
            if point not in used:
                used.add(point)
                points[v] = point
                break
    return points


def metric_weight(p, q):
    return max(1, math.ceil(math.hypot(p[0] - q[0], p[1] - q[1])))


def connected_undirected_edges(n, m, rng):
    maxm = n * (n - 1) // 2
    if not n - 1 <= m <= maxm:
        raise ValueError(f"Dla grafu nieskierowanego spójnego n={n}, m musi być w zakresie {n-1}..{maxm}.")
    order = list(range(1, n + 1))
    rng.shuffle(order)
    edge_set = set()
    for i in range(1, n):
        u = order[i]
        v = order[rng.randrange(i)]
        edge_set.add(tuple(sorted((u, v))))
    rest = [
        (u, v)
        for u in range(1, n + 1)
        for v in range(u + 1, n + 1)
        if (u, v) not in edge_set
    ]
    rng.shuffle(rest)
    edge_set.update(rest[:m - len(edge_set)])
    return sorted(edge_set)


def connected_dag_edges(n, m, rng):
    maxm = n * (n - 1) // 2
    if not n - 1 <= m <= maxm:
        raise ValueError(f"DAG spójny słabo: m musi być w zakresie {n-1}..{maxm}.")
    order = list(range(1, n + 1))
    rng.shuffle(order)
    pairs = set()
    for i in range(1, n):
        pairs.add((order[i - 1], order[i]))
    remaining = [
        (order[i], order[j])
        for i in range(n)
        for j in range(i + 1, n)
        if (order[i], order[j]) not in pairs
    ]
    rng.shuffle(remaining)
    pairs.update(remaining[:m - len(pairs)])
    return sorted(pairs), order


def directed_flow_edges(n, m, rng):
    maxm = n * (n - 1)
    if not n - 1 <= m <= maxm:
        raise ValueError(f"Graf przepływowy: m musi być w zakresie {n-1}..{maxm}.")
    chain = [(i, i + 1) for i in range(1, n)]
    edge_set = set(chain)
    all_arcs = [
        (u, v)
        for u in range(1, n + 1)
        for v in range(1, n + 1)
        if u != v and (u, v) not in edge_set
    ]
    rng.shuffle(all_arcs)
    edge_set.update(all_arcs[:m - len(edge_set)])
    return sorted(edge_set)


def make_weighted_edges(pairs, points):
    return [(u, v, metric_weight(points[u], points[v])) for u, v in pairs]


def build_adjacency(n, edges, directed=False, value_key=2):
    adjacency = {u: [] for u in range(1, n + 1)}
    for u, v, value in edges:
        adjacency[u].append((v, value))
        if not directed:
            adjacency[v].append((u, value))
    for vertex in adjacency:
        adjacency[vertex].sort(key=lambda item: item[0])
    return adjacency


def bfs(adj, start=1):
    seen = {start}
    order = []
    queue = deque([start])
    while queue:
        u = queue.popleft()
        order.append(u)
        for v, _ in adj[u]:
            if v not in seen:
                seen.add(v)
                queue.append(v)
    return order


def dfs(adj, start=1):
    seen = set()
    order = []

    def visit(u):
        seen.add(u)
        order.append(u)
        for v, _ in adj[u]:
            if v not in seen:
                visit(v)

    visit(start)
    return order


def dijkstra(adj, start=1, target=None):
    import heapq

    dist = {v: math.inf for v in adj}
    prev = {v: None for v in adj}
    dist[start] = 0
    heap = [(0, start)]
    while heap:
        distance, u = heapq.heappop(heap)
        if distance != dist[u]:
            continue
        for v, weight in adj[u]:
            new_distance = distance + weight
            if new_distance < dist[v]:
                dist[v] = new_distance
                prev[v] = u
                heapq.heappush(heap, (new_distance, v))
    if target is None:
        return dist, prev
    if dist[target] == math.inf:
        return None, math.inf
    path, current = [], target
    while current is not None:
        path.append(current)
        current = prev[current]
    return list(reversed(path)), dist[target]


def topological_sort(adj, n):
    indegree = [0] * (n + 1)
    for u in adj:
        for v, _ in adj[u]:
            indegree[v] += 1
    ready = [v for v in range(1, n + 1) if indegree[v] == 0]
    ready.sort()
    result = []
    while ready:
        u = ready.pop(0)
        result.append(u)
        for v, _ in adj[u]:
            indegree[v] -= 1
            if indegree[v] == 0:
                ready.append(v)
                ready.sort()
    if len(result) != n:
        raise RuntimeError("Wygenerowany graf zawiera cykl (to nie powinno się zdarzyć).")
    return result


def kruskal(n, edges):
    parent = list(range(n + 1))
    rank = [0] * (n + 1)

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    chosen, total = [], 0
    for u, v, weight in sorted(edges, key=lambda edge: (edge[2], edge[0], edge[1])):
        root_u, root_v = find(u), find(v)
        if root_u != root_v:
            if rank[root_u] < rank[root_v]:
                root_u, root_v = root_v, root_u
            parent[root_v] = root_u
            if rank[root_u] == rank[root_v]:
                rank[root_u] += 1
            chosen.append((u, v, weight))
            total += weight
            if len(chosen) == n - 1:
                break
    return chosen, total


def edmonds_karp(n, edges, source=1, sink=None):
    if sink is None:
        sink = n
    residual = [[0] * (n + 1) for _ in range(n + 1)]
    for u, v, capacity in edges:
        residual[u][v] += capacity
    flow = 0
    augmentations = []
    while True:
        parent = [-1] * (n + 1)
        parent[source] = source
        queue = deque([source])
        while queue and parent[sink] == -1:
            u = queue.popleft()
            for v in range(1, n + 1):
                if residual[u][v] > 0 and parent[v] == -1:
                    parent[v] = u
                    queue.append(v)
                    if v == sink:
                        break
        if parent[sink] == -1:
            break
        bottleneck = math.inf
        v = sink
        path = [sink]
        while v != source:
            u = parent[v]
            bottleneck = min(bottleneck, residual[u][v])
            v = u
            path.append(v)
        path.reverse()
        v = sink
        while v != source:
            u = parent[v]
            residual[u][v] -= bottleneck
            residual[v][u] += bottleneck
            v = u
        flow += bottleneck
        augmentations.append((path, int(bottleneck)))
    return flow, augmentations


def graph_matrix(n, edges, directed=False):
    matrix = [[0] * n for _ in range(n)]
    for u, v, value in edges:
        matrix[u - 1][v - 1] = value
        if not directed:
            matrix[v - 1][u - 1] = value
    return matrix


def graph_coordinates(n, rng):
    return make_points(n, rng)
