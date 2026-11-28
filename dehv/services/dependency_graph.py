"""
Requirement Dependency Graph, Cycle Detection, and Topological Sorter.
Pure-Python DAG manager without mandatory external graph library dependencies.
"""

from typing import List, Dict, Set, Tuple, Any, Optional
from collections import defaultdict, deque


class DependencyGraphManager:
    """
    Manages the Directed Acyclic Graph (DAG) of institutional requirements.
    Implements cycle detection, depth calculation, and topological sorting in linear time O(V + E).
    """

    def __init__(self, policies: List[Dict[str, Any]]):
        self.policies = policies
        self.nodes: Set[str] = set()
        self.adj_list: Dict[str, Set[str]] = defaultdict(set)      # parent -> set of children
        self.pred_list: Dict[str, Set[str]] = defaultdict(set)     # child -> set of parents
        self.policy_map: Dict[str, Dict[str, Any]] = {}
        self._build_graph()

    def _build_graph(self):
        for pol in self.policies:
            req_id = pol.get("requirement_id") or pol.get("policy_id")
            if not req_id:
                continue
            self.nodes.add(req_id)
            self.policy_map[req_id] = pol
            deps = pol.get("dependencies", [])
            for dep in deps:
                self.nodes.add(dep)
                # Directed edge: dep (parent prerequisite) -> req_id (child)
                self.adj_list[dep].add(req_id)
                self.pred_list[req_id].add(dep)

    def has_cycles(self) -> bool:
        """Checks if graph contains any directed cycle using standard 3-color DFS."""
        visited: Dict[str, int] = {}  # 0: unvisited, 1: visiting, 2: visited

        def dfs(node: str) -> bool:
            visited[node] = 1
            for neighbor in self.adj_list.get(node, ()):
                state = visited.get(neighbor, 0)
                if state == 1:
                    return True  # Back-edge = cycle!
                if state == 0 and dfs(neighbor):
                    return True
            visited[node] = 2
            return False

        for n in self.nodes:
            if visited.get(n, 0) == 0:
                if dfs(n):
                    return True
        return False

    def get_topological_order(self) -> List[str]:
        """
        Computes topological ordering using Kahn's algorithm.
        Raises ValueError if a cycle is present in the policy graph.
        """
        in_degree = {n: len(self.pred_list[n]) for n in self.nodes}
        queue = deque(sorted([n for n, d in in_degree.items() if d == 0]))
        order = []

        while queue:
            curr = queue.popleft()
            order.append(curr)
            for child in sorted(self.adj_list[curr]):
                in_degree[child] -= 1
                if in_degree[child] == 0:
                    queue.append(child)

        if len(order) < len(self.nodes):
            remaining = set(self.nodes) - set(order)
            raise ValueError(f"Cycle detected in requirement dependency graph involving: {sorted(list(remaining))}")

        return order

    def get_dependencies(self, req_id: str) -> List[str]:
        """Returns immediate parent requirements (prerequisites) that req_id depends on."""
        return sorted(list(self.pred_list.get(req_id, set())))

    def get_dependents(self, req_id: str) -> List[str]:
        """Returns immediate child requirements that depend on req_id."""
        return sorted(list(self.adj_list.get(req_id, set())))

    def get_depth(self, req_id: str, visited: Optional[Set[str]] = None) -> int:
        """Computes longest path depth from root prerequisite to req_id."""
        if visited is None:
            visited = set()
        if req_id in visited:
            return 0
        visited.add(req_id)
        parents = self.get_dependencies(req_id)
        if not parents:
            return 0
        return 1 + max(self.get_depth(p, visited.copy()) for p in parents)
