import math
import time
from dataclasses import dataclass

DEFAULT_TAU = 0.3
DEFAULT_K = 1.0


@dataclass
class LevelRow:
    depth: int
    nodes: int
    internal: int
    leaves: int
    child_edges: int

    @property
    def avg_fanout(self):
        return self.child_edges / self.internal if self.internal else None


@dataclass
class FanoutStats:
    depth: int
    fanout: dict
    mean: float
    std: float
    std_sample: float
    cv: float
    min: int
    max: int

    def band(self, k=DEFAULT_K):
        return self.mean - k * self.std, self.mean + k * self.std

    def is_uneven(self, tau=DEFAULT_TAU):
        return self.cv > tau

    def flags(self, tau=DEFAULT_TAU, k=DEFAULT_K):
        if not self.is_uneven(tau):
            return {}
        lo, hi = self.band(k)
        out = {}
        for u, f in self.fanout.items():
            if f > hi:
                out[u] = "quá tải"
            elif f < lo:
                out[u] = "quá ít"
        return out


def mean_std(values):
    n = len(values)
    mu = sum(values) / n
    ss = sum((x - mu) ** 2 for x in values)
    return mu, math.sqrt(ss / n), (math.sqrt(ss / (n - 1)) if n > 1 else 0.0)


def level_table(tree):
    rows = []
    for d, nodes in enumerate(tree.levels()):
        internal = [u for u in nodes if not tree.is_leaf(u)]
        rows.append(LevelRow(d, len(nodes), len(internal), len(nodes) - len(internal),
                             sum(len(tree.children[u]) for u in internal)))
    return rows


def verify_identities(tree):
    I, L = len(tree.internals()), len(tree.leaves())
    return [
        ("|V| = |E| + 1", tree.n_vertices, tree.n_edges + 1),
        ("|V| = I + L", tree.n_vertices, I + L),
        ("Σ số con = |E|", sum(len(c) for c in tree.children.values()), tree.n_edges),
        ("Σ deg(v) = 2|E|", sum(tree.degree(u) for u in tree.units), 2 * tree.n_edges),
    ]


def fanout_stats(tree):
    result = []
    for d, nodes in enumerate(tree.levels()):
        fo = {u: len(tree.children[u]) for u in nodes if not tree.is_leaf(u)}
        if not fo:
            continue
        mu, sd, sds = mean_std(list(fo.values()))
        result.append(FanoutStats(d, fo, mu, sd, sds, sd / mu, min(fo.values()), max(fo.values())))
    return result


def branch_summary(tree, depth=1):
    leaves = tree.leaf_counts()
    trips = tree.subtree_sum("trips_per_day")
    total_l, total_t = leaves[tree.root], trips[tree.root] or 1
    rows = []
    for u in tree.level(depth):
        sub_internal = 0
        stack = [u]
        while stack:
            x = stack.pop()
            if not tree.is_leaf(x):
                sub_internal += 1
            stack.extend(tree.children[x])
        rows.append({
            "id": u, "name": tree.name(u), "children": len(tree.children[u]), "internal": sub_internal,
            "leaves": leaves[u], "leaf_share": leaves[u] / total_l,
            "trips": trips[u], "trip_share": trips[u] / total_t,
        })
    return rows


def min_height(m, L):
    h, capacity = 0, 1
    while capacity < L:
        capacity *= m
        h += 1
    return h


def mary_table(L, actual_h, ms=range(2, 9)):
    rows = []
    for m in ms:
        I = math.ceil((L - 1) / (m - 1))
        L_full = (m - 1) * I + 1
        rows.append({
            "m": m, "I": I, "n": m * I + 1, "L_full": L_full, "pad": L_full - L,
            "divisible": (L - 1) % (m - 1) == 0, "h_min": min_height(m, L),
            "capacity": m ** actual_h, "fits": m ** actual_h >= L,
        })
    return rows


def check_full_mary(tree, m):
    I, L, n, h = len(tree.internals()), len(tree.leaves()), tree.n_vertices, tree.height
    return {
        "m": m, "h": h, "n": n, "I": I, "L": L,
        "full": tree.is_full_mary(m),
        "L_formula": (m - 1) * I + 1, "n_formula": m * I + 1,
        "ok_L": L == (m - 1) * I + 1, "ok_n": n == m * I + 1,
        "ok_bound": L <= m ** h, "ok_hmin": h >= min_height(m, L),
        "perfect": L == m ** h,
    }


def load_stats(tree, depth):
    trips = tree.subtree_sum("trips_per_day")
    loads = {u: trips[u] for u in tree.level(depth) if not tree.is_leaf(u)}
    mu, sd, _ = mean_std(list(loads.values()))
    return loads, mu, sd, sd / mu


def time_call(fn, repeats=5):
    fn()
    best = []
    for _ in range(repeats):
        t0 = time.perf_counter()
        fn()
        best.append(time.perf_counter() - t0)
    return sum(best) / len(best) * 1000


def benchmark_leaf_counts(sizes, builder, repeats=5):
    rows = []
    for n in sizes:
        tree = builder(n)
        naive = time_call(lambda: {u: tree.leaf_count_naive(u) for u in tree.units}, repeats)
        dp = time_call(tree.leaf_counts, repeats)
        rows.append({"n": n, "height": tree.height, "naive_ms": naive, "dp_ms": dp, "ratio": naive / dp})
    return rows
