import math
import os
import random
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.analysis import check_full_mary, fanout_stats, level_table, min_height, verify_identities
from src.datasets import (
    build_example_excerpt, build_example_infographic, build_main_tree, build_perfect_mary, build_random_full_mary,
    build_random_tree,
)
from src.models import RootedTree, TreeError, Unit
from src.rebalance import propose


def networkx_reference(tree):
    try:
        import networkx as nx
    except ImportError:
        return None
    g = nx.DiGraph()
    g.add_nodes_from(tree.units)
    g.add_edges_from(tree.edges)
    und = g.to_undirected()
    return {
        "is_tree": nx.is_tree(und),
        "depth": nx.single_source_shortest_path_length(und, tree.root),
        "leaves": {u for u in g.nodes if g.out_degree(u) == 0},
    }


class TestDeTai5(unittest.TestCase):
    def test_example_1_infographic(self):
        """Ví dụ 1 (hình đề bài): |V| = 10, |E| = 9, L = 6, I = 4; bảng tầng khớp đề."""
        t = build_example_infographic()
        self.assertEqual((t.n_vertices, t.n_edges, len(t.leaves()), len(t.internals())), (10, 9, 6, 4))
        rows = [(r.nodes, r.internal, r.leaves) for r in level_table(t)]
        self.assertEqual(rows, [(1, 1, 0), (3, 3, 0), (6, 0, 6)])
        self.assertAlmostEqual(level_table(t)[1].avg_fanout, 2.0)

    def test_example_2_excerpt(self):
        """Ví dụ 2 (bảng trích đoạn): lá nằm ở hai tầng khác nhau, công thức vẫn đúng."""
        t = build_example_excerpt()
        self.assertEqual(sorted({t.depth[u] for u in t.leaves()}), [1, 2])
        self.assertTrue(all(a == b for _, a, b in verify_identities(t)))

    def test_main_dataset_constraints(self):
        """Dữ liệu chính: cây hợp lệ, 3–4 tầng, ≥ 60 bến xe, phân bổ không đều."""
        t = build_main_tree()
        self.assertIn(t.height + 1, (3, 4))
        self.assertGreaterEqual(len(t.leaves()), 60)
        self.assertGreater(max(s.cv for s in fanout_stats(t)), 0.3)
        self.assertTrue(all(t.units[u].kind == "ben_xe" for u in t.leaves()))

    def test_identities_on_random_trees(self):
        """|V| = |E| + 1 và Σ deg = 2|E| trên 200 cây ngẫu nhiên."""
        for seed in range(200):
            t = build_random_tree(random.Random(seed).randint(2, 300), seed, depth_bias=(seed % 5) / 5)
            for name, a, b in verify_identities(t):
                self.assertEqual(a, b, f"{name} sai ở seed {seed}")

    def test_full_mary_formulas(self):
        """Cây m-phân đầy đủ: L = (m−1)I + 1, n = mI + 1, L ≤ m^h; cây hoàn hảo có L = m^h."""
        for m in range(2, 8):
            for h in range(1, 5):
                c = check_full_mary(build_perfect_mary(m, h), m)
                self.assertTrue(c["full"] and c["ok_L"] and c["ok_n"] and c["perfect"])
            for seed in range(20):
                c = check_full_mary(build_random_full_mary(m, 1 + seed * 3, seed), m)
                self.assertTrue(c["full"] and c["ok_L"] and c["ok_n"] and c["ok_bound"] and c["ok_hmin"])

    def test_min_height_integer(self):
        """h_min tính bằng số nguyên khớp định nghĩa m^(h−1) < L ≤ m^h, kể cả L là lũy thừa đúng."""
        for m in range(2, 11):
            for L in range(1, 2000):
                h = min_height(m, L)
                self.assertGreaterEqual(m ** h, L)
                if h > 0:
                    self.assertLess(m ** (h - 1), L)
        self.assertEqual(min_height(5, 125), 3)
        self.assertEqual(min_height(6, 216), 3)
        self.assertEqual(math.ceil(math.log(125, 5)), 4)

    def test_invalid_inputs_rejected(self):
        """Từ chối: khuyên, hai cha, nhiều gốc, chu trình, mã không tồn tại, loại đơn vị sai."""
        bad = [
            [("A", "B"), ("B", "B")],
            [("A", "B"), ("A", "C"), ("C", "B")],
            [("A", "B"), ("C", "D")],
            [("R", "X"), ("A", "B"), ("B", "C"), ("C", "A")],
        ]
        for pairs in bad:
            with self.assertRaises(TreeError):
                RootedTree.from_pairs(pairs)
        with self.assertRaises(TreeError):
            RootedTree({"A": Unit("A", "A")}, [("A", "Z")])
        with self.assertRaises(TreeError):
            Unit("X", "X", "kho")

    def test_bfs_matches_independent_references(self):
        """Độ sâu BFS khớp DFS độc lập và NetworkX (nếu có); số lá DP khớp cách đếm riêng."""
        trees = [build_main_tree()] + [build_random_tree(400, s, depth_bias=0.8) for s in range(10)]
        for t in trees:
            self.assertEqual(t.depth, t.dfs_depths())
            dp = t.leaf_counts()
            self.assertTrue(all(dp[u] == t.leaf_count_naive(u) for u in t.units))
            ref = networkx_reference(t)
            if ref:
                self.assertTrue(ref["is_tree"])
                self.assertEqual(ref["depth"], t.depth)
                self.assertEqual(ref["leaves"], set(t.leaves()))

    def test_rebalance_preserves_stations_and_reduces_cv(self):
        """Tái cân bằng: giữ nguyên 69 bến, vẫn là cây, CV tầng lệch giảm xuống dưới ngưỡng."""
        t = build_main_tree()
        props, new = propose(t)
        self.assertEqual(set(new.leaves()), set(t.leaves()))
        self.assertEqual(new.n_vertices, new.n_edges + 1)
        before = {s.depth: s.cv for s in fanout_stats(t)}
        after = {s.depth: s.cv for s in fanout_stats(new)}
        self.assertLess(after[2], 0.3)
        self.assertLess(after[2], before[2])
        self.assertEqual([p.action for p in props], ["Tách", "Tách", "Gộp"])
        self.assertTrue(all(p.grouping == "theo cụm địa lý" for p in props if p.action == "Tách"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
