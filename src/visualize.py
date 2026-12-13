import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from .analysis import DEFAULT_K, DEFAULT_TAU

BLUE = "#257de0"
ORANGE = "#f47230"
AQUA = "#00b894"
GRAY = "#666666"
INK = "#191919"
LIGHT = "#bbbbbb"

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "axes.edgecolor": "#cccccc",
    "axes.labelcolor": GRAY,
    "xtick.color": GRAY,
    "ytick.color": GRAY,
    "axes.spines.top": False,
    "axes.spines.right": False,
})


def _save(fig, path):
    fig.tight_layout()
    fig.savefig(path, dpi=170)
    plt.close(fig)


def _layout(tree):
    x, counter = {}, [0]

    def place(u):
        if tree.is_leaf(u):
            x[u] = counter[0]
            counter[0] += 1
            return
        for c in tree.children[u]:
            place(c)
        x[u] = sum(x[c] for c in tree.children[u]) / len(tree.children[u])

    place(tree.root)
    return x


def _short(name):
    return name.replace("BX ", "").replace("KV ", "")


def plot_tree(tree, path, title, flagged=None, new_ids=None, leaf_labels=True):
    flagged, new_ids = flagged or {}, set(new_ids or [])
    x = _layout(tree)
    n_leaves = len(tree.leaves())
    fig, ax = plt.subplots(figsize=(max(9, n_leaves * 0.26), 8 if leaf_labels else 5))
    for p, c in tree.edges:
        ax.plot([x[p], x[c]], [-tree.depth[p], -tree.depth[c]], color=LIGHT, lw=0.8, zorder=1)
    stagger = {}
    for nodes in tree.levels():
        inner = sorted((u for u in nodes if not tree.is_leaf(u)), key=lambda u: x[u])
        for i, u in enumerate(inner):
            stagger[u] = i % 2
    for u in tree.units:
        y = -tree.depth[u]
        if tree.is_leaf(u):
            ax.scatter(x[u], y, s=28, color=ORANGE, zorder=2, edgecolors="white", linewidths=1)
            if leaf_labels:
                ax.text(x[u], y - 0.08, _short(tree.name(u)), rotation=90, ha="center", va="top", fontsize=6.5, color=INK)
            else:
                ax.text(x[u], y - 0.12, tree.name(u), ha="center", va="top", fontsize=9, color=INK)
            continue
        edge = INK if u in flagged else ("#008a17" if u in new_ids else "white")
        lw = 2.2 if (u in flagged or u in new_ids) else 1.5
        ax.scatter(x[u], y, s=110, color=BLUE, zorder=3, edgecolors=edge, linewidths=lw)
        dy = 0.1 + (0.32 * stagger[u] if leaf_labels else 0)
        tag = f" [{flagged[u]}]" if u in flagged else ""
        ax.text(x[u], y + dy, f"{_short(tree.name(u))}{tag}\n({len(tree.children[u])} con)", ha="center", va="bottom",
                fontsize=7.5 if leaf_labels else 9, color=INK,
                bbox=dict(facecolor="white", edgecolor="none", pad=0.5))
    ax.scatter([], [], s=110, color=BLUE, label="Đỉnh trong (đơn vị quản lý)")
    ax.scatter([], [], s=28, color=ORANGE, label="Lá (bến xe)")
    if flagged:
        ax.scatter([], [], s=110, color=BLUE, edgecolors=INK, linewidths=2.2, label="Đơn vị lệch (ngoài TB ± σ)")
    if new_ids:
        ax.scatter([], [], s=110, color=BLUE, edgecolors="#008a17", linewidths=2.2, label="Đơn vị mới sau tách/gộp")
    ax.legend(loc="upper right", frameon=False, fontsize=9)
    ax.set_yticks([-d for d in range(tree.height + 1)])
    ax.set_yticklabels([f"Tầng {d}" for d in range(tree.height + 1)])
    ax.set_xticks([])
    ax.spines["bottom"].set_visible(False)
    ax.set_ylim(-tree.height - (0.75 if leaf_labels else 0.45), 0.75)
    ax.set_xlim(-1, n_leaves)
    ax.set_title(title, fontsize=13, color=INK, loc="left")
    _save(fig, path)


def plot_bfs_steps(tree, steps, path, picks):
    x = _layout(tree)
    fig, axes = plt.subplots(2, (len(picks) + 1) // 2, figsize=(10, 7.2))
    axes = axes.flatten()
    visited_by = {}
    for s in steps:
        visited_by[s.step] = set(st.node for st in steps if st.step <= s.step)
    for ax, k in zip(axes, picks):
        s = steps[k - 1]
        done = visited_by[k]
        for p, c in tree.edges:
            hot = p == s.node and c in s.pushed
            ax.plot([x[p], x[c]], [-tree.depth[p], -tree.depth[c]], color=ORANGE if hot else LIGHT,
                    lw=2.2 if hot else 1, zorder=1)
        for u in tree.units:
            if u == s.node:
                col = ORANGE
            elif u in done:
                col = AQUA
            elif u in s.queue_after:
                col = BLUE
            else:
                col = "#dddddd"
            ax.scatter(x[u], -tree.depth[u], s=420, color=col, zorder=2, edgecolors="white", linewidths=1.5)
            ax.text(x[u], -tree.depth[u], u, ha="center", va="center", fontsize=8.5, color="white" if col != "#dddddd" else INK, zorder=3)
            ax.text(x[u], -tree.depth[u] - 0.28, f"d={tree.depth[u]}" if (u in done or u in s.queue_after or u == s.node) else "d=?",
                    ha="center", va="top", fontsize=8, color=GRAY)
        q = ", ".join(s.queue_after) if s.queue_after else "rỗng"
        ax.set_title(f"Bước {k}: lấy {s.node} (tầng {s.depth})\nHàng đợi: [{q}]", fontsize=10, color=INK, loc="left")
        ax.axis("off")
        ax.set_ylim(-tree.height - 0.6, 0.4)
    handles = [plt.Line2D([], [], marker="o", ls="", color=c, markersize=9) for c in (ORANGE, AQUA, BLUE, "#dddddd")]
    fig.legend(handles, ["Đỉnh đang lấy ra", "Đã duyệt", "Đang trong hàng đợi", "Chưa phát hiện"],
               loc="lower center", ncol=4, frameon=False, fontsize=10)
    fig.tight_layout(rect=(0, 0.05, 1, 1))
    fig.savefig(path, dpi=170)
    plt.close(fig)


def plot_level_bars(rows, path):
    labels = [f"Tầng {r.depth}" for r in rows]
    inner = [r.internal for r in rows]
    leaves = [r.leaves for r in rows]
    fig, ax = plt.subplots(figsize=(7, 3.8))
    ax.bar(labels, inner, color=BLUE, width=0.55, label="Đỉnh trong")
    ax.bar(labels, leaves, bottom=inner, color=ORANGE, width=0.55, label="Lá", edgecolor="white", linewidth=2)
    for i, (a, b) in enumerate(zip(inner, leaves)):
        ax.text(i, a + b + 1, f"{a} trong / {b} lá", ha="center", fontsize=9, color=INK)
    ax.set_ylabel("Số đỉnh")
    ax.set_ylim(0, max(a + b for a, b in zip(inner, leaves)) * 1.15)
    ax.legend(frameon=False)
    ax.set_title("Số đỉnh trong và số lá theo từng tầng (dữ liệu chính)", loc="left", color=INK)
    _save(fig, path)


def _fanout_panel(ax, tree, st, title, y_max, tau, k):
    items = sorted(st.fanout.items(), key=lambda t: -t[1])
    names = [_short(tree.name(u)) for u, _ in items]
    vals = [v for _, v in items]
    lo, hi = st.band(k)
    flags = st.flags(tau, k)
    cols = [ORANGE if u in flags else BLUE for u, _ in items]
    ax.axhspan(lo, hi, color="#eeeeee", zorder=0)
    ax.bar(range(len(vals)), vals, color=cols, width=0.6, zorder=2)
    ax.axhline(st.mean, color=GRAY, lw=1, ls="--", zorder=3)
    ax.text(len(vals) - 0.5, st.mean + 0.25, f"TB = {st.mean:.2f}", ha="right", fontsize=8, color=GRAY)
    for i, v in enumerate(vals):
        ax.text(i, v + 0.2, str(v), ha="center", fontsize=8, color=INK)
    ax.set_xticks(range(len(vals)))
    ax.set_xticklabels(names, rotation=40, ha="right", fontsize=7.5)
    ax.set_ylim(0, y_max)
    ax.set_ylabel("Fan-out (số con trực tiếp)")
    ax.set_title(f"{title}\nσ = {st.std:.2f}, CV = {st.cv:.2f}", loc="left", fontsize=10, color=INK)


def plot_fanout_compare(tree_a, st_a, tree_b, st_b, path, tau=DEFAULT_TAU, k=DEFAULT_K):
    y_max = max(st_a.max, st_b.max) + 2
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(13, 5), sharey=True)
    _fanout_panel(a1, tree_a, st_a, "Trước tái cân bằng", y_max, tau, k)
    _fanout_panel(a2, tree_b, st_b, "Sau tái cân bằng", y_max, tau, k)
    fig.suptitle(f"Fan-out tầng {st_a.depth} (vùng xám = TB ± σ; cam = đơn vị lệch khi CV > {tau})",
                 x=0.01, ha="left", fontsize=11, color=INK)
    _save(fig, path)


def plot_branch_share(rows, path):
    names = [r["name"].replace("CN ", "") for r in rows]
    a = [r["leaf_share"] * 100 for r in rows]
    b = [r["trip_share"] * 100 for r in rows]
    fig, ax = plt.subplots(figsize=(7, 3.8))
    xs = range(len(names))
    ax.bar([i - 0.18 for i in xs], a, width=0.34, color=BLUE, label="Tỷ trọng số bến xe")
    ax.bar([i + 0.18 for i in xs], b, width=0.34, color=ORANGE, label="Tỷ trọng lượt xe/ngày")
    for i in xs:
        ax.text(i - 0.18, a[i] + 1, f"{a[i]:.1f}%", ha="center", fontsize=8.5, color=INK)
        ax.text(i + 0.18, b[i] + 1, f"{b[i]:.1f}%", ha="center", fontsize=8.5, color=INK)
    ax.set_xticks(list(xs))
    ax.set_xticklabels(names)
    ax.set_ylim(0, max(a + b) * 1.2)
    ax.set_ylabel("%")
    ax.legend(frameon=False, fontsize=9)
    ax.set_title("Tỷ trọng bến xe và lượt xe theo chi nhánh miền", loc="left", color=INK)
    _save(fig, path)


def plot_mary(rows, I_actual, h_actual, path):
    ms = [r["m"] for r in rows]
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(11, 3.9))
    a1.bar(ms, [r["I"] for r in rows], color=BLUE, width=0.6)
    a1.axhline(I_actual, color=ORANGE, lw=1.6, ls="--")
    a1.text(ms[-1] + 0.4, I_actual + 1, f"I hiện tại = {I_actual}", ha="right", fontsize=8.5, color=ORANGE)
    for m, r in zip(ms, rows):
        a1.text(m, r["I"] + 1, str(r["I"]), ha="center", fontsize=8.5, color=INK)
    a1.set_xlabel("m")
    a1.set_ylabel("Số đỉnh trong cần thiết I")
    a1.set_title("I = ⌈(L − 1)/(m − 1)⌉ với L = 69", loc="left", fontsize=10, color=INK)
    a2.bar(ms, [r["h_min"] for r in rows], color=[BLUE if r["h_min"] <= h_actual else ORANGE for r in rows], width=0.6)
    a2.axhline(h_actual, color=GRAY, lw=1.2, ls="--")
    for m, r in zip(ms, rows):
        a2.text(m, r["h_min"] + 0.12, str(r["h_min"]), ha="center", fontsize=8.5, color=INK)
    a2.set_xlabel("m")
    a2.set_ylabel("Chiều cao tối thiểu")
    a2.set_title(f"h ≥ ⌈log_m L⌉ (nét đứt: h hiện tại = {h_actual}; cam: phải thêm tầng)", loc="left", fontsize=10, color=INK)
    _save(fig, path)


def plot_threshold(rows, path):
    ks = sorted(set(r["k"] for r in rows))
    colors = [BLUE, ORANGE, AQUA]
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(11, 3.9))
    for col, k in zip(colors, ks):
        sub = [r for r in rows if r["k"] == k]
        taus = [r["tau"] for r in sub]
        a1.plot(taus, [r["max_cv_after"] for r in sub], color=col, lw=2, marker="o", markersize=5, label=f"k = {k:g}")
        a2.plot(taus, [r["splits"] + r["merges"] for r in sub], color=col, lw=2, marker="o", markersize=5, label=f"k = {k:g}")
    for ax in (a1, a2):
        ax.axvline(DEFAULT_TAU, color=GRAY, ls="--", lw=1)
        ax.set_xlabel("Ngưỡng τ (CV > τ thì xem là lệch)")
        ax.legend(frameon=False, fontsize=8.5)
    a1.set_ylabel("CV lớn nhất sau điều chỉnh")
    a1.set_title("CV lớn nhất các tầng sau đề xuất", loc="left", fontsize=10, color=INK)
    a2.set_ylabel("Số thao tác tách + gộp")
    a2.set_title("Số thay đổi tổ chức cần thực hiện", loc="left", fontsize=10, color=INK)
    _save(fig, path)


def plot_benchmark(rows, path):
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(11, 3.9))
    deep = [r for r in rows if r["shape"] == "sâu"]
    ns = [r["n"] for r in deep]
    a1.plot(ns, [r["naive_ms"] for r in deep], color=ORANGE, lw=2, marker="o", markersize=5, label="Đếm riêng từng đỉnh")
    a1.plot(ns, [r["dp_ms"] for r in deep], color=BLUE, lw=2, marker="o", markersize=5, label="Một lượt hậu thứ tự (DP)")
    a1.set_xscale("log")
    a1.set_yscale("log")
    a1.set_xlabel("Số đỉnh |V|")
    a1.set_ylabel("Thời gian (ms, thang log)")
    a1.legend(frameon=False, fontsize=8.5)
    a1.set_title("Cây sâu: thời gian đếm lá mọi cây con", loc="left", fontsize=10, color=INK)
    shapes = ["nông", "sâu"]
    width = 0.38
    for j, (shape, col) in enumerate(zip(shapes, (BLUE, ORANGE))):
        sub = [r for r in rows if r["shape"] == shape]
        xs = [i + (j - 0.5) * width for i in range(len(sub))]
        a2.bar(xs, [r["ratio"] for r in sub], width=width, color=col, label=f"Cây {shape}")
        for x, r in zip(xs, sub):
            a2.text(x, r["ratio"] + 0.6, f"{r['ratio']:.0f}×", ha="center", fontsize=7.5, color=INK)
    a2.set_xticks(range(len(ns)))
    a2.set_xticklabels([str(n) for n in ns])
    a2.set_xlabel("Số đỉnh |V|")
    a2.set_ylabel("Tỉ số đếm riêng / DP")
    a2.legend(frameon=False, fontsize=8.5)
    a2.set_title("Tỉ số thời gian theo dạng cây", loc="left", fontsize=10, color=INK)
    _save(fig, path)


def plot_load(tree_a, loads_a, tree_b, loads_b, path):
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(13, 4.6), sharey=True)
    for ax, tree, loads, title in ((a1, tree_a, loads_a, "Trước"), (a2, tree_b, loads_b, "Sau")):
        items = sorted(loads[0].items(), key=lambda t: -t[1])
        ax.bar(range(len(items)), [v for _, v in items], color=BLUE, width=0.6)
        ax.axhline(loads[1], color=GRAY, ls="--", lw=1)
        ax.set_xticks(range(len(items)))
        ax.set_xticklabels([_short(tree.name(u)) for u, _ in items], rotation=40, ha="right", fontsize=7.5)
        ax.set_ylabel("Lượt xe xuất bến/ngày (mô phỏng)")
        ax.set_title(f"{title} tái cân bằng – CV theo tải = {loads[3]:.2f}", loc="left", fontsize=10, color=INK)
    _save(fig, path)
