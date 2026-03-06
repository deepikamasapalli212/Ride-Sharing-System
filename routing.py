import heapq
import math


def ensure_node(graph: dict, node: str) -> None:
    if node not in graph:
        graph[node] = []


def euclidean(locations: dict, node_a: str, node_b: str) -> float:
    ax, ay = locations[node_a]
    bx, by = locations[node_b]
    return math.hypot(ax - bx, ay - by)


def dijkstra(graph: dict, source: str, target: str):
    # Heap-based shortest path: O((V+E) log V).
    pq = [(0.0, source)]
    best = {source: 0.0}
    parent = {source: None}

    while pq:
        dist, node = heapq.heappop(pq)
        if dist > best[node]:
            continue
        if node == target:
            break
        for neighbor, weight in graph.get(node, []):
            nd = dist + weight
            if nd < best.get(neighbor, float("inf")):
                best[neighbor] = nd
                parent[neighbor] = node
                heapq.heappush(pq, (nd, neighbor))

    if target not in best:
        return float("inf"), []

    path = []
    cur = target
    while cur is not None:
        path.append(cur)
        cur = parent[cur]
    path.reverse()
    return best[target], path


def a_star(graph: dict, locations: dict, source: str, target: str):
    # A* with straight-line heuristic.
    open_set = [(euclidean(locations, source, target), 0.0, source)]
    g_score = {source: 0.0}
    parent = {source: None}

    while open_set:
        _, cost_so_far, node = heapq.heappop(open_set)
        if node == target:
            break
        for neighbor, weight in graph.get(node, []):
            tentative = cost_so_far + weight
            if tentative < g_score.get(neighbor, float("inf")):
                g_score[neighbor] = tentative
                parent[neighbor] = node
                f_score = tentative + euclidean(locations, neighbor, target)
                heapq.heappush(open_set, (f_score, tentative, neighbor))

    if target not in g_score:
        return float("inf"), []

    path = []
    cur = target
    while cur is not None:
        path.append(cur)
        cur = parent[cur]
    path.reverse()
    return g_score[target], path


def solve_route(graph: dict, locations: dict, source: str, target: str, algorithm: str):
    if algorithm == "astar":
        return a_star(graph, locations, source, target)
    return dijkstra(graph, source, target)
