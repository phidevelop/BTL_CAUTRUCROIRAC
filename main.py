import argparse
import json
import os
import sys

from src.analysis import (
    DEFAULT_K, DEFAULT_TAU, benchmark_leaf_counts, branch_summary, check_full_mary, fanout_stats,
    level_table, load_stats, mary_table, verify_identities,
)
from src.datasets import (
    GRAPHS, build_main_tree, tree_to_dict, build_perfect_mary, build_random_full_mary, build_random_tree, export_tree_files,
)
from src.models import RootedTree, TreeError
from src.rebalance import propose, threshold_sensitivity

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "output")
DATA = os.path.join(ROOT, "data")
LINE = "=" * 78


def head(title):
    print(f"\n{LINE}\n{title}\n{LINE}")


def fmt(x, nd=2):
    return f"{x:.{nd}f}".replace(".", ",")


def print_levels(tree):
    rows = level_table(tree)
    print(f"  {'Tầng':<6}{'Số đỉnh':>9}{'Đỉnh trong':>12}{'Lá':>6}{'Σ số con':>10}{'Fan-out TB':>12}")
    for r in rows:
        avg = fmt(r.avg_fanout) if r.avg_fanout is not None else "-"
        print(f"  {r.depth:<6}{r.nodes:>9}{r.internal:>12}{r.leaves:>6}{r.child_edges:>10}{avg:>12}")
    print(f"  {'Tổng':<6}{sum(r.nodes for r in rows):>9}{sum(r.internal for r in rows):>12}"
          f"{sum(r.leaves for r in rows):>6}{sum(r.child_edges for r in rows):>10}")
    return rows


def print_identities(tree):
    out = verify_identities(tree)
    for name, a, b in out:
        print(f"  {name:<18}: {a} = {b}  ->  {'ĐÚNG' if a == b else 'SAI'}")
    return out


def section_examples():
    head("1. KIỂM CHỨNG HAI VÍ DỤ TRONG ĐỀ BÀI")
    res = {}
    for key, label in (("vidu1", "Ví dụ 1 (hình minh họa đề, 10 đỉnh)"), ("vidu2", "Ví dụ 2 (bảng trích đoạn đề, 6 đỉnh)")):
        t = GRAPHS[key]()
        print(f"\n• {label}: |V| = {t.n_vertices}, |E| = {t.n_edges}, I = {len(t.internals())}, "
              f"L = {len(t.leaves())}, h = {t.height}, cân bằng = {t.is_balanced()}")
        print_levels(t)
        print_identities(t)
        res[key] = {"V": t.n_vertices, "E": t.n_edges, "I": len(t.internals()), "L": len(t.leaves()),
                    "h": t.height, "balanced": t.is_balanced()}
    t = GRAPHS["vidu1"]()
    _, _, steps = t.bfs(record_trace=True)
    print("\n  Vết BFS trên Ví dụ 1:")
    for s in steps:
        print(f"   Bước {s.step:>2}: lấy {s.node:<3} (tầng {s.depth}) | đưa vào: {', '.join(s.pushed) or '-':<12}"
              f" | hàng đợi: [{', '.join(s.queue_after)}]")
    return res


def section_main(tree):
    head("2. XÂY DỰNG CÂY TỪ DỮ LIỆU CHÍNH")
    print(f"  Gốc: {tree.name(tree.root)} | |V| = {tree.n_vertices} | |E| = {tree.n_edges} | h = {tree.height}")
    print(f"  Đỉnh trong I = {len(tree.internals())} | Lá L = {len(tree.leaves())} | Fan-out lớn nhất = {tree.max_children()}")
    print(f"  Hợp lệ: 1 gốc, mỗi đỉnh 1 cha, không khuyên, liên thông, |E| = |V| − 1")
    print(f"  Cây cân bằng (mọi lá ở tầng h hoặc h−1): {tree.is_balanced()}")
    same = tree.dfs_depths() == tree.depth
    print(f"  Đối chiếu độ sâu BFS với DFS độc lập: {'khớp' if same else 'KHÔNG khớp'} ({tree.n_vertices} đỉnh)")
    return {"V": tree.n_vertices, "E": tree.n_edges, "h": tree.height, "I": len(tree.internals()),
            "L": len(tree.leaves()), "balanced": tree.is_balanced(), "max_children": tree.max_children(),
            "bfs_dfs_match": same}


def section_levels(tree):
    head("3. ĐẾM ĐỈNH TRONG / LÁ THEO TẦNG VÀ KIỂM CHỨNG CÔNG THỨC")
    rows = print_levels(tree)
    print()
    ids = print_identities(tree)
    return {"levels": [r.__dict__ | {"avg": r.avg_fanout} for r in rows],
            "identities": [{"name": n, "left": a, "right": b} for n, a, b in ids]}


def section_fanout(tree, tau, k):
    head(f"4. FAN-OUT THEO TẦNG (ngưỡng τ = {fmt(tau, 1)}, dải TB ± {k:g}σ)")
    stats = fanout_stats(tree)
    print(f"  {'Tầng':<6}{'Số ĐT':>7}{'TB':>8}{'σ (n)':>8}{'s (n−1)':>9}{'CV':>7}{'Min':>6}{'Max':>6}  Đánh giá")
    for s in stats:
        ev = "LỆCH" if s.is_uneven(tau) else "đồng đều"
        print(f"  {s.depth:<6}{len(s.fanout):>7}{fmt(s.mean):>8}{fmt(s.std):>8}{fmt(s.std_sample):>9}{fmt(s.cv):>7}"
              f"{s.min:>6}{s.max:>6}  {ev}")
    out = []
    for s in stats:
        lo, hi = s.band(k)
        flags = s.flags(tau, k)
        print(f"\n  Tầng {s.depth}: TB ± σ = [{fmt(lo)}; {fmt(hi)}]")
        for u, f in sorted(s.fanout.items(), key=lambda t: -t[1]):
            print(f"    {tree.name(u):<34}{f:>4}  {flags.get(u, '')}")
        out.append({"depth": s.depth, "mean": s.mean, "std": s.std, "std_sample": s.std_sample, "cv": s.cv,
                    "min": s.min, "max": s.max, "lo": lo, "hi": hi,
                    "fanout": [{"id": u, "name": tree.name(u), "f": f, "flag": flags.get(u, "")}
                               for u, f in sorted(s.fanout.items(), key=lambda t: -t[1])]})
    return out


def section_branches(tree):
    head("5. PHÂN BỐ BẾN XE THEO CHI NHÁNH (số lá của cây con)")
    rows = branch_summary(tree)
    print(f"  {'Chi nhánh':<18}{'Con TT':>7}{'Đỉnh trong':>12}{'Số bến':>8}{'Tỷ trọng':>10}{'Lượt xe':>9}{'Tỷ trọng':>10}")
    for r in rows:
        print(f"  {r['name']:<18}{r['children']:>7}{r['internal']:>12}{r['leaves']:>8}{fmt(r['leaf_share'] * 100, 1) + '%':>10}"
              f"{r['trips']:>9}{fmt(r['trip_share'] * 100, 1) + '%':>10}")
    return rows


def section_mary(tree):
    head("6. SO SÁNH VỚI CÂY m-PHÂN ĐẦY ĐỦ")
    L, I, h = len(tree.leaves()), len(tree.internals()), tree.height
    print(f"  Hiện tại: L = {L}, I = {I}, h = {h}, fan-out TB toàn cây = |E|/I = {tree.n_edges}/{I} = {fmt(tree.n_edges / I)}")
    print("  I = (L−1)/(m−1);  n = m·I + 1;  L ≤ m^h  =>  h ≥ ⌈log_m L⌉\n")
    rows = mary_table(L, h)
    print(f"  {'m':<4}{'I cần':>7}{'n':>6}{'L đầy đủ':>10}{'Lá bù':>7}{'h_min':>7}{'m^h':>8}  So với h = {h}")
    for r in rows:
        cmp = "bằng" if r["h_min"] == h else ("thấp hơn" if r["h_min"] < h else "phải thêm tầng")
        print(f"  {r['m']:<4}{r['I']:>7}{r['n']:>6}{r['L_full']:>10}{r['pad']:>7}{r['h_min']:>7}{r['capacity']:>8}  {cmp}")
    return rows


def section_mary_verify():
    head("7. KIỂM CHỨNG CÔNG THỨC TRÊN CÂY m-PHÂN ĐẦY ĐỦ SINH TỰ ĐỘNG")
    cases = []
    for m in range(2, 7):
        for h in range(1, 5):
            cases.append(("hoàn hảo", check_full_mary(build_perfect_mary(m, h), m)))
    for m in range(2, 7):
        for seed, internal in enumerate((5, 20, 60)):
            cases.append(("ngẫu nhiên", check_full_mary(build_random_full_mary(m, internal, seed), m)))
    ok = sum(1 for _, c in cases if c["full"] and c["ok_L"] and c["ok_n"] and c["ok_bound"] and c["ok_hmin"])
    print(f"  {'Loại':<11}{'m':>3}{'h':>4}{'n':>6}{'I':>5}{'L':>6}{'(m−1)I+1':>10}{'L ≤ m^h':>9}{'L = m^h':>9}")
    for kind, c in cases:
        if kind == "hoàn hảo" and c["h"] not in (2, 4):
            continue
        if kind == "ngẫu nhiên" and c["I"] == 5:
            continue
        print(f"  {kind:<11}{c['m']:>3}{c['h']:>4}{c['n']:>6}{c['I']:>5}{c['L']:>6}{c['L_formula']:>10}"
              f"{'đúng' if c['ok_bound'] else 'sai':>9}{'có' if c['perfect'] else 'không':>9}")
    print(f"\n  Kết quả: {ok}/{len(cases)} cây thỏa đồng thời L = (m−1)I + 1, n = mI + 1, L ≤ m^h và h ≥ ⌈log_m L⌉")
    return {"total": len(cases), "ok": ok, "cases": [dict(c, kind=k) for k, c in cases]}


def section_rebalance(tree, tau, k):
    head("8. ĐỀ XUẤT TÁI CÂN BẰNG")
    props, new = propose(tree, tau, k)
    if not props:
        print("  Không có tầng nào có CV vượt ngưỡng.")
    for i, p in enumerate(props, 1):
        names = " + ".join(tree.name(t) for t in p.targets)
        after = " + ".join(map(str, p.after))
        print(f"  {i}. [{p.action}] {names}: {p.reason} -> {after} bến/đơn vị ({p.grouping})")
        for nid in p.new_ids:
            print(f"       • {new.name(nid)}: {len(new.children[nid])} bến")
    before = {s.depth: s for s in fanout_stats(tree)}
    after = {s.depth: s for s in fanout_stats(new)}
    print(f"\n  {'Tầng':<6}{'σ trước':>9}{'σ sau':>8}{'CV trước':>10}{'CV sau':>8}")
    for d in sorted(before):
        print(f"  {d:<6}{fmt(before[d].std):>9}{fmt(after[d].std):>8}{fmt(before[d].cv):>10}{fmt(after[d].cv):>8}")
    print(f"\n  Cây mới: |V| = {new.n_vertices}, |E| = {new.n_edges}, I = {len(new.internals())}, L = {len(new.leaves())}, "
          f"h = {new.height}; |V| = |E| + 1: {'ĐÚNG' if new.n_vertices == new.n_edges + 1 else 'SAI'}")
    data = {
        "proposals": [p.__dict__ | {"target_names": [tree.name(t) for t in p.targets],
                                    "new_names": [new.name(x) for x in p.new_ids]} for p in props],
        "before": {d: {"std": s.std, "cv": s.cv, "mean": s.mean} for d, s in before.items()},
        "after": {d: {"std": s.std, "cv": s.cv, "mean": s.mean} for d, s in after.items()},
        "new_tree": {"V": new.n_vertices, "E": new.n_edges, "I": len(new.internals()), "L": len(new.leaves()), "h": new.height},
        "after_fanout": [{"name": new.name(u), "f": f} for u, f in sorted(after[2].fanout.items(), key=lambda t: -t[1])] if 2 in after else [],
    }
    return props, new, data


def section_threshold(tree):
    head("9. ĐỘ NHẠY THEO NGƯỠNG τ VÀ HỆ SỐ DẢI k")
    taus = [0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7]
    rows = threshold_sensitivity(tree, taus, [0.5, 1.0, 1.5])
    print(f"  {'k':<5}{'τ':>5}  {'Tầng lệch':<12}{'Tách':>5}{'Gộp':>5}{'I sau':>7}{'CV tầng 1':>11}{'CV tầng 2':>11}")
    for r in rows:
        lv = ",".join(map(str, r["uneven_levels"])) or "-"
        print(f"  {fmt(r['k'], 1):<5}{fmt(r['tau'], 1):>5}  {lv:<12}{r['splits']:>5}{r['merges']:>5}{r['internal_after']:>7}"
              f"{fmt(r['cv_after'][1]):>11}{fmt(r['cv_after'][2]):>11}")
    return rows


def section_load(tree, new):
    head("10. MỞ RỘNG: ĐỘ ĐỒNG ĐỀU THEO TẢI (lượt xe xuất bến/ngày, mô phỏng)")
    a, b = load_stats(tree, 2), load_stats(new, 2)
    print(f"  Trước: TB = {fmt(a[1], 1)} lượt/khu vực, σ = {fmt(a[2], 1)}, CV theo tải = {fmt(a[3])}")
    print(f"  Sau  : TB = {fmt(b[1], 1)} lượt/khu vực, σ = {fmt(b[2], 1)}, CV theo tải = {fmt(b[3])}")
    top = sorted(b[0].items(), key=lambda t: -t[1])[:3]
    print("  Ba khu vực tải cao nhất sau điều chỉnh: " + "; ".join(f"{new.name(u)} {v}" for u, v in top))
    return a, b


def section_benchmark(quick):
    head("11. HIỆU NĂNG: ĐẾM SỐ LÁ MỌI CÂY CON (đếm riêng từng đỉnh vs một lượt DP)")
    sizes = [1000, 2000, 4000] if quick else [1000, 2000, 4000, 8000, 16000]
    rows = []
    for shape, bias in (("nông", 0.0), ("sâu", 0.97)):
        for r in benchmark_leaf_counts(sizes, lambda n: build_random_tree(n, 42 + n, depth_bias=bias), repeats=3 if quick else 7):
            rows.append(r | {"shape": shape})
    print(f"  {'Dạng cây':<10}{'|V|':>7}{'h':>6}{'Đếm riêng (ms)':>17}{'DP (ms)':>10}{'Tỉ số':>8}")
    for r in rows:
        print(f"  {r['shape']:<10}{r['n']:>7}{r['height']:>6}{fmt(r['naive_ms']):>17}{fmt(r['dp_ms']):>10}{fmt(r['ratio'], 1) + '×':>8}")
    return rows


def export_web():
    with open(os.path.join(ROOT, "assets", "web_template.html"), encoding="utf-8") as f:
        html = f.read()
    data = {key: tree_to_dict(fn()) for key, fn in GRAPHS.items()}
    with open(os.path.join(ROOT, "web_demo.html"), "w", encoding="utf-8") as f:
        f.write(html.replace("__DATA__", json.dumps(data, ensure_ascii=False)))


def run_all(tau, k, quick):
    os.makedirs(OUT, exist_ok=True)
    tree = build_main_tree()
    for key, fn in GRAPHS.items():
        export_tree_files(fn(), DATA, key)
    result = {"tau": tau, "k": k}
    result["examples"] = section_examples()
    result["main"] = section_main(tree)
    result.update(section_levels(tree))
    result["fanout"] = section_fanout(tree, tau, k)
    result["branches"] = section_branches(tree)
    result["mary"] = section_mary(tree)
    result["mary_verify"] = section_mary_verify()
    props, new, result["rebalance"] = section_rebalance(tree, tau, k)
    result["threshold"] = section_threshold(tree)
    a, b = section_load(tree, new)
    result["load"] = {"before": {"mean": a[1], "std": a[2], "cv": a[3]}, "after": {"mean": b[1], "std": b[2], "cv": b[3]}}
    result["benchmark"] = section_benchmark(quick)
    export_tree_files(new, OUT, "cay_sau_tai_can_bang")
    with open(os.path.join(OUT, "ket_qua.json"), "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=1, default=str)
    head("12. XUẤT FILE")
    print("  data/: main_*, vidu1_*, vidu2_* (CSV + JSON)")
    print("  output/: ket_qua.json, cay_sau_tai_can_bang_* (CSV + JSON)")
    export_web()
    print("  web_demo.html: giao diện chạy độc lập trên trình duyệt")
    if "--no-plot" not in sys.argv:
        from src import visualize as vz
        st_a = {s.depth: s for s in fanout_stats(tree)}
        st_b = {s.depth: s for s in fanout_stats(new)}
        flagged = {}
        for s in st_a.values():
            flagged.update(s.flags(tau, k))
        new_ids = [x for p in props for x in p.new_ids]
        vz.plot_tree(tree, os.path.join(OUT, "cay_hien_tai.png"), "Cây quản lý phân cấp bến bãi – hiện tại", flagged=flagged)
        vz.plot_tree(new, os.path.join(OUT, "cay_sau_tai_can_bang.png"), "Cây quản lý phân cấp bến bãi – sau tái cân bằng", new_ids=new_ids)
        ex = GRAPHS["vidu1"]()
        vz.plot_tree(ex, os.path.join(OUT, "vidu1.png"), "Ví dụ 1 trong đề: 10 đỉnh, 6 lá", leaf_labels=False)
        _, _, steps = ex.bfs(record_trace=True)
        vz.plot_bfs_steps(ex, steps, os.path.join(OUT, "bfs_tung_buoc.png"), [1, 2, 4, 10])
        vz.plot_level_bars(level_table(tree), os.path.join(OUT, "dinh_trong_la_theo_tang.png"))
        vz.plot_fanout_compare(tree, st_a[2], new, st_b[2], os.path.join(OUT, "fan_out_truoc_sau.png"), tau, k)
        vz.plot_branch_share(result["branches"], os.path.join(OUT, "ty_trong_chi_nhanh.png"))
        vz.plot_mary(result["mary"], len(tree.internals()), tree.height, os.path.join(OUT, "so_sanh_m_phan.png"))
        vz.plot_threshold(result["threshold"], os.path.join(OUT, "do_nhay_nguong.png"))
        vz.plot_benchmark(result["benchmark"], os.path.join(OUT, "hieu_nang.png"))
        vz.plot_load(tree, a, new, b, os.path.join(OUT, "tai_theo_khu_vuc.png"))
        print("  output/: 11 hình PNG")


def interactive(tau, k):
    tree = build_main_tree()
    while True:
        print(f"\n{LINE}\nPHÂN TÍCH CÂY QUẢN LÝ PHÂN CẤP BẾN BÃI  (τ = {tau}, k = {k:g})\n{LINE}")
        print(" 1. Kiểm chứng hai ví dụ trong đề bài")
        print(" 2. Thông tin cây và đếm đỉnh trong / lá theo tầng")
        print(" 3. Fan-out, độ lệch chuẩn, hệ số biến thiên")
        print(" 4. Phân bố bến xe theo chi nhánh")
        print(" 5. So sánh với cây m-phân đầy đủ")
        print(" 6. Tính nhanh: nhập L và m")
        print(" 7. Đề xuất tái cân bằng")
        print(" 8. Đổi ngưỡng τ và hệ số k")
        print(" 9. Nạp dữ liệu từ file CSV")
        print(" 0. Thoát")
        choice = input("Chọn: ").strip()
        try:
            if choice == "1":
                section_examples()
            elif choice == "2":
                section_main(tree)
                section_levels(tree)
            elif choice == "3":
                section_fanout(tree, tau, k)
            elif choice == "4":
                section_branches(tree)
            elif choice == "5":
                section_mary(tree)
            elif choice == "6":
                L = int(input("  Số lá L: "))
                m = int(input("  m (≥ 2): "))
                r = mary_table(L, 0, [m])[0]
                print(f"  I = ⌈{L - 1}/{m - 1}⌉ = {r['I']}, n = {r['n']}, lá bù = {r['pad']}, h tối thiểu = {r['h_min']}")
            elif choice == "7":
                section_rebalance(tree, tau, k)
            elif choice == "8":
                tau = float(input("  τ: ").replace(",", "."))
                k = float(input("  k: ").replace(",", "."))
            elif choice == "9":
                tree = RootedTree.from_csv(input("  File đơn vị (id,name,kind,cluster,trips_per_day): ").strip(),
                                           input("  File cạnh (parent,child): ").strip())
                section_main(tree)
            elif choice == "0":
                break
        except (TreeError, ValueError, OSError) as e:
            print(f"  Lỗi: {e}")


def main():
    ap = argparse.ArgumentParser(description="Đề tài 5 – Phân tích cây quản lý phân cấp bến bãi")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--interactive", action="store_true")
    ap.add_argument("--tau", type=float, default=DEFAULT_TAU)
    ap.add_argument("--k", type=float, default=DEFAULT_K)
    ap.add_argument("--quick", action="store_true")
    ap.add_argument("--no-plot", action="store_true")
    args = ap.parse_args()
    if args.all:
        run_all(args.tau, args.k, args.quick)
    else:
        interactive(args.tau, args.k)


if __name__ == "__main__":
    main()
