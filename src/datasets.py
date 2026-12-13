import csv
import json
import os
import random

from .models import RootedTree, Unit

MAIN_STRUCTURE = [
    ("TS", "Trụ sở chính", "tru_so", None),
    ("CN-MB", "CN Miền Bắc", "chi_nhanh", "TS"),
    ("CN-MT", "CN Miền Trung", "chi_nhanh", "TS"),
    ("CN-MN", "CN Miền Nam", "chi_nhanh", "TS"),
    ("KV-HN", "KV Hà Nội", "khu_vuc", "CN-MB"),
    ("KV-HPQN", "KV Hải Phòng – Quảng Ninh", "khu_vuc", "CN-MB"),
    ("KV-TBAC", "KV Tây Bắc", "khu_vuc", "CN-MB"),
    ("KV-DBAC", "KV Đông Bắc", "khu_vuc", "CN-MB"),
    ("KV-BTB", "KV Bắc Trung Bộ", "khu_vuc", "CN-MT"),
    ("KV-DNQN", "KV Đà Nẵng – Quảng Nam", "khu_vuc", "CN-MT"),
    ("KV-NTB", "KV Nam Trung Bộ", "khu_vuc", "CN-MT"),
    ("KV-TNG", "KV Tây Nguyên", "khu_vuc", "CN-MT"),
    ("KV-HCM", "KV TP.HCM", "khu_vuc", "CN-MN"),
    ("KV-DNB", "KV Đông Nam Bộ", "khu_vuc", "CN-MN"),
    ("KV-TNB", "KV Tây Nam Bộ", "khu_vuc", "CN-MN"),
]

MAIN_STATIONS = {
    "KV-HN": [
        ("Giáp Bát", 950, "Nội thành"), ("Mỹ Đình", 1100, "Nội thành"), ("Nước Ngầm", 620, "Nội thành"),
        ("Gia Lâm", 540, "Nội thành"), ("Yên Nghĩa", 480, "Nội thành"), ("Hà Đông", 300, "Nội thành"),
        ("Sơn Tây", 180, "Ngoại thành"), ("Thường Tín", 90, "Ngoại thành"), ("Phùng", 70, "Ngoại thành"),
        ("Sóc Sơn", 110, "Ngoại thành"), ("Đông Anh", 120, "Ngoại thành"), ("Mê Linh", 60, "Ngoại thành"),
    ],
    "KV-HPQN": [("Niệm Nghĩa", 260, ""), ("Lạc Long", 220, ""), ("Thượng Lý", 180, ""), ("Bãi Cháy", 210, ""), ("Móng Cái", 150, "")],
    "KV-TBAC": [("Điện Biên", 90, ""), ("Sơn La", 120, ""), ("Lai Châu", 60, "")],
    "KV-DBAC": [("Lạng Sơn", 140, ""), ("Cao Bằng", 90, ""), ("Thái Nguyên", 200, ""), ("Bắc Giang", 170, "")],
    "KV-BTB": [("Phía Bắc Thanh Hóa", 260, ""), ("Phía Tây Thanh Hóa", 120, ""), ("Bắc Vinh", 230, ""),
               ("Chợ Vinh", 150, ""), ("Hà Tĩnh", 140, ""), ("Đồng Hới", 130, "")],
    "KV-DNQN": [("Trung tâm Đà Nẵng", 520, ""), ("Tam Kỳ", 140, ""), ("Hội An", 110, ""), ("Quảng Ngãi", 160, "")],
    "KV-NTB": [("Quy Nhơn", 210, ""), ("Phía Nam Nha Trang", 240, ""), ("Phan Thiết", 190, "")],
    "KV-TNG": [("Đức Long Gia Lai", 180, ""), ("Liên tỉnh Đà Lạt", 260, "")],
    "CN-MT": [("Phía Nam Huế", 200, "")],
    "KV-HCM": [
        ("Miền Đông mới", 1250, "Đông – Bắc"), ("Miền Đông cũ", 420, "Đông – Bắc"), ("Ngã Tư Ga", 260, "Đông – Bắc"),
        ("Ký Túc Xá", 150, "Đông – Bắc"), ("Văn Thánh", 120, "Đông – Bắc"),
        ("An Sương", 640, "Tây – Tây Bắc"), ("Củ Chi", 160, "Tây – Tây Bắc"), ("Hóc Môn", 110, "Tây – Tây Bắc"),
        ("Tân Phú", 90, "Tây – Tây Bắc"), ("Miền Tây", 1180, "Tây – Tây Bắc"),
        ("Chợ Lớn", 380, "Nam"), ("Quận 8", 210, "Nam"), ("Bình Chánh", 130, "Nam"), ("Nhà Bè", 70, "Nam"), ("Cần Giờ", 60, "Nam"),
    ],
    "KV-DNB": [("Biên Hòa", 420, ""), ("Vũng Tàu", 380, ""), ("Bà Rịa", 160, ""), ("Thủ Dầu Một", 300, ""),
               ("Tây Ninh", 190, ""), ("Đồng Xoài", 130, "")],
    "KV-TNB": [("Trung tâm Cần Thơ", 560, ""), ("Mỹ Tho", 240, ""), ("Bến Tre", 170, ""), ("Vĩnh Long", 160, ""),
               ("Long Xuyên", 200, ""), ("Rạch Giá", 190, ""), ("Cà Mau", 210, ""), ("Sóc Trăng", 150, "")],
}

STATION_ORDER = ["KV-HN", "KV-HPQN", "KV-TBAC", "KV-DBAC", "KV-BTB", "KV-DNQN", "KV-NTB", "KV-TNG", "CN-MT",
                 "KV-HCM", "KV-DNB", "KV-TNB"]


def build_main_tree():
    units, edges = {}, []
    for uid, name, kind, parent in MAIN_STRUCTURE:
        units[uid] = Unit(uid, name, kind)
        if parent:
            edges.append((parent, uid))
    k = 0
    for parent in STATION_ORDER:
        for name, trips, cluster in MAIN_STATIONS[parent]:
            k += 1
            uid = f"BX{k:02d}"
            units[uid] = Unit(uid, f"BX {name}", "ben_xe", cluster, trips)
            edges.append((parent, uid))
    return RootedTree(units, edges)


def build_example_infographic():
    units = {"V0": Unit("V0", "Tổng công ty", "tru_so")}
    edges = []
    for i, n in enumerate(["Miền Bắc", "Miền Trung", "Miền Nam"], 1):
        units[f"V{i}"] = Unit(f"V{i}", f"Chi nhánh {n}", "chi_nhanh")
        edges.append(("V0", f"V{i}"))
    for j, letter in enumerate("ABCDEF"):
        uid = f"V{4 + j}"
        units[uid] = Unit(uid, f"BX {letter}", "ben_xe")
        edges.append((f"V{1 + j // 2}", uid))
    return RootedTree(units, edges)


def build_example_excerpt():
    units = {
        "TS": Unit("TS", "Trụ sở chính", "tru_so"),
        "MB": Unit("MB", "Chi nhánh Miền Bắc", "chi_nhanh"),
        "MT": Unit("MT", "Chi nhánh Miền Trung", "chi_nhanh"),
        "MN": Unit("MN", "Chi nhánh Miền Nam", "chi_nhanh"),
        "A": Unit("A", "Bến xe A", "ben_xe"),
        "B": Unit("B", "Bến xe B", "ben_xe"),
    }
    edges = [("TS", "MB"), ("TS", "MT"), ("TS", "MN"), ("MN", "A"), ("MN", "B")]
    return RootedTree(units, edges)


def build_perfect_mary(m, h):
    pairs, frontier, k = [], ["n0"], 1
    for _ in range(h):
        nxt = []
        for p in frontier:
            for _ in range(m):
                c = f"n{k}"
                k += 1
                pairs.append((p, c))
                nxt.append(c)
        frontier = nxt
    return RootedTree.from_pairs(pairs, root="n0")


def build_random_full_mary(m, internal_count, seed):
    rng = random.Random(seed)
    pairs, leaves, k = [], ["n0"], 1
    for _ in range(internal_count):
        p = leaves.pop(rng.randrange(len(leaves)))
        for _ in range(m):
            c = f"n{k}"
            k += 1
            pairs.append((p, c))
            leaves.append(c)
    return RootedTree.from_pairs(pairs, root="n0")


def build_random_tree(n, seed, depth_bias=0.0):
    rng = random.Random(seed)
    pairs = []
    for i in range(1, n):
        if depth_bias and rng.random() < depth_bias:
            p = i - 1
        else:
            p = rng.randrange(i)
        pairs.append((f"n{p}", f"n{i}"))
    return RootedTree.from_pairs(pairs, root="n0")


GRAPHS = {
    "main": build_main_tree,
    "vidu1": build_example_infographic,
    "vidu2": build_example_excerpt,
}


def tree_to_dict(tree):
    return {
        "root": tree.root,
        "units": [
            {"id": u.id, "name": u.name, "kind": u.kind, "cluster": u.cluster, "trips_per_day": u.trips_per_day}
            for u in tree.units.values()
        ],
        "edges": [{"parent": p, "child": c} for p, c in tree.edges],
    }


def export_tree_files(tree, folder, prefix):
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, f"{prefix}_units.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["id", "name", "kind", "cluster", "trips_per_day"])
        for u in tree.units.values():
            w.writerow([u.id, u.name, u.kind, u.cluster, u.trips_per_day])
    with open(os.path.join(folder, f"{prefix}_edges.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["parent", "child"])
        w.writerows(tree.edges)
    with open(os.path.join(folder, f"{prefix}.json"), "w", encoding="utf-8") as f:
        json.dump(tree_to_dict(tree), f, ensure_ascii=False, indent=1)
