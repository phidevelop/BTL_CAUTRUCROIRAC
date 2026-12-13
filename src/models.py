import csv
from collections import deque
from dataclasses import dataclass, field

KIND_LABELS = {
    "tru_so": "Trụ sở chính",
    "chi_nhanh": "Chi nhánh vùng",
    "khu_vuc": "Khu vực",
    "ben_xe": "Bến xe",
}


class TreeError(ValueError):
    pass


@dataclass(frozen=True)
class Unit:
    id: str
    name: str
    kind: str = "ben_xe"
    cluster: str = ""
    trips_per_day: int = 0

    def __post_init__(self):
        if not self.id.strip():
            raise TreeError("Mã đơn vị không được rỗng")
        if self.kind not in KIND_LABELS:
            raise TreeError(f"Loại đơn vị '{self.kind}' của '{self.id}' không hợp lệ")
        if self.trips_per_day < 0:
            raise TreeError(f"Lượt xe/ngày của '{self.id}' phải không âm")


@dataclass
class BfsStep:
    step: int
    node: str
    depth: int
    pushed: list
    queue_after: list


@dataclass
class RootedTree:
    units: dict
    edges: list
    children: dict = field(init=False)
    parent: dict = field(init=False)
    root: str = field(init=False)
    depth: dict = field(init=False)
    order: list = field(init=False)

    def __post_init__(self):
        self.children = {u: [] for u in self.units}
        self.parent = {}
        seen = set()
        for p, c in self.edges:
            if p not in self.units or c not in self.units:
                raise TreeError(f"Cạnh ({p}, {c}) chứa mã đơn vị không tồn tại")
            if p == c:
                raise TreeError(f"Khuyên tại đỉnh '{p}'")
            if (p, c) in seen:
                raise TreeError(f"Cạnh ({p}, {c}) bị lặp")
            if c in self.parent:
                raise TreeError(f"Đỉnh '{c}' có hai cha: '{self.parent[c]}' và '{p}'")
            seen.add((p, c))
            self.parent[c] = p
            self.children[p].append(c)
        roots = [u for u in self.units if u not in self.parent]
        if len(roots) != 1:
            raise TreeError(f"Cây phải có đúng 1 gốc, tìm thấy {len(roots)}: {roots[:5]}")
        self.root = roots[0]
        self.depth, self.order, _ = self.bfs()
        if len(self.order) != len(self.units):
            missing = [u for u in self.units if u not in self.depth]
            raise TreeError(f"Không liên thông hoặc có chu trình, không tới được: {missing[:5]}")
        if len(self.edges) != len(self.units) - 1:
            raise TreeError("Vi phạm |E| = |V| - 1")

    @classmethod
    def from_pairs(cls, pairs, root=None):
        ids = []
        for p, c in pairs:
            for x in (p, c):
                if x not in ids:
                    ids.append(x)
        if root and root not in ids:
            ids.insert(0, root)
        units = {}
        for x in ids:
            units[x] = Unit(x, x, "khu_vuc")
        return cls(units, list(pairs))

    @classmethod
    def from_csv(cls, units_path, edges_path):
        units = {}
        with open(units_path, encoding="utf-8") as f:
            for row in csv.DictReader(f):
                u = Unit(row["id"].strip(), row["name"].strip(), row["kind"].strip(),
                         row.get("cluster", "").strip(), int(row.get("trips_per_day") or 0))
                if u.id in units:
                    raise TreeError(f"Mã đơn vị '{u.id}' bị trùng")
                units[u.id] = u
        with open(edges_path, encoding="utf-8") as f:
            edges = [(r["parent"].strip(), r["child"].strip()) for r in csv.DictReader(f)]
        return cls(units, edges)

    def bfs(self, record_trace=False):
        depth = {self.root: 0}
        order, steps = [], []
        queue = deque([self.root])
        while queue:
            u = queue.popleft()
            order.append(u)
            pushed = []
            for v in self.children[u]:
                if v in depth:
                    continue
                depth[v] = depth[u] + 1
                queue.append(v)
                pushed.append(v)
            if record_trace:
                steps.append(BfsStep(len(order), u, depth[u], pushed, list(queue)))
        return depth, order, steps

    def dfs_depths(self):
        depth = {self.root: 0}
        stack = [self.root]
        while stack:
            u = stack.pop()
            for v in self.children[u]:
                depth[v] = depth[u] + 1
                stack.append(v)
        return depth

    @property
    def n_vertices(self):
        return len(self.units)

    @property
    def n_edges(self):
        return len(self.edges)

    @property
    def height(self):
        return max(self.depth.values())

    def is_leaf(self, u):
        return not self.children[u]

    def leaves(self):
        return [u for u in self.order if self.is_leaf(u)]

    def internals(self):
        return [u for u in self.order if not self.is_leaf(u)]

    def level(self, d):
        return [u for u in self.order if self.depth[u] == d]

    def levels(self):
        result = [[] for _ in range(self.height + 1)]
        for u in self.order:
            result[self.depth[u]].append(u)
        return result

    def degree(self, u):
        return len(self.children[u]) + (0 if u == self.root else 1)

    def name(self, u):
        return self.units[u].name

    def leaf_count_naive(self, u):
        count, stack = 0, [u]
        while stack:
            x = stack.pop()
            if self.is_leaf(x):
                count += 1
            else:
                stack.extend(self.children[x])
        return count

    def leaf_counts(self):
        count = {}
        for u in reversed(self.order):
            count[u] = 1 if self.is_leaf(u) else sum(count[c] for c in self.children[u])
        return count

    def subtree_sum(self, attr):
        total = {}
        for u in reversed(self.order):
            own = getattr(self.units[u], attr) if self.is_leaf(u) else 0
            total[u] = own + sum(total[c] for c in self.children[u])
        return total

    def is_balanced(self):
        h = self.height
        return all(self.depth[u] >= h - 1 for u in self.leaves())

    def is_full_mary(self, m):
        return all(len(self.children[u]) == m for u in self.internals())

    def max_children(self):
        return max(len(c) for c in self.children.values())
