import math
from dataclasses import dataclass

from .analysis import DEFAULT_K, DEFAULT_TAU, fanout_stats
from .models import RootedTree, Unit


@dataclass
class Proposal:
    action: str
    depth: int
    targets: list
    before: list
    after: list
    new_ids: list
    reason: str
    grouping: str


def _even_groups(items, k):
    q, r = divmod(len(items), k)
    out, i = [], 0
    for j in range(k):
        size = q + (1 if j < r else 0)
        out.append(items[i:i + size])
        i += size
    return out


def _cluster_groups(tree, u):
    kids = tree.children[u]
    labels = [tree.units[c].cluster for c in kids]
    if not all(labels):
        return None
    groups = {}
    for c, lab in zip(kids, labels):
        groups.setdefault(lab, []).append(c)
    return list(groups.items())


def _vn(x):
    return f"{x:.2f}".replace(".", ",")


def _short(name):
    return name.replace("KV ", "")


def _build(root, units, children):
    ordered, edges, queue = {}, [], [root]
    while queue:
        u = queue.pop(0)
        ordered[u] = units[u]
        for c in children[u]:
            edges.append((u, c))
        queue.extend(children[u])
    return RootedTree(ordered, edges)


def propose(tree, tau=DEFAULT_TAU, k=DEFAULT_K):
    units = dict(tree.units)
    children = {u: list(c) for u, c in tree.children.items()}
    parent = dict(tree.parent)
    proposals = []

    def replace_child(p, old, news):
        lst = children[p]
        i = lst.index(old)
        children[p] = lst[:i] + news + lst[i + 1:]

    depths = sorted({s.depth for s in fanout_stats(tree)}, reverse=True)
    for depth in depths:
        current = _build(tree.root, units, children)
        st = next((s for s in fanout_stats(current) if s.depth == depth), None)
        if st is None or not st.is_uneven(tau):
            continue
        lo, hi = st.band(k)
        target = max(2, round(st.mean))
        for u, f in sorted(st.fanout.items(), key=lambda t: -t[1]):
            if f <= hi:
                continue
            clustered = _cluster_groups(current, u)
            if clustered and len(clustered) > 1 and all(len(g) <= hi for _, g in clustered):
                groups, how = clustered, "theo cụm địa lý"
            else:
                n_groups = math.ceil(f / target)
                groups = [(str(j), g) for j, g in enumerate(_even_groups(children[u], n_groups), 1)]
                how = "chia đều theo thứ tự"
            new_ids = []
            for j, (label, g) in enumerate(groups, 1):
                nid = f"{u}-{j}"
                suffix = label if how == "theo cụm địa lý" else f"nhóm {label}"
                units[nid] = Unit(nid, f"{units[u].name} – {suffix}", units[u].kind)
                children[nid] = list(g)
                for c in g:
                    parent[c] = nid
                parent[nid] = parent[u]
                new_ids.append(nid)
            replace_child(parent[u], u, new_ids)
            del units[u], children[u], parent[u]
            proposals.append(Proposal("Tách", depth, [u], [f], [len(g) for _, g in groups], new_ids,
                                      f"{f} > TB + {k:g}σ = {_vn(hi)}", how))
        merged = set()
        for x, f in sorted(st.fanout.items(), key=lambda t: t[1]):
            if f >= lo or x in merged or x not in units:
                continue
            p = parent[x]
            cands = [y for y in children[p]
                     if y != x and y in st.fanout and y not in merged
                     and st.fanout[y] <= hi and st.fanout[y] + f <= hi]
            if not cands:
                continue
            y = min(cands, key=lambda t: st.fanout[t])
            nid = f"{y}+{x.split('-', 1)[-1]}"
            units[nid] = Unit(nid, f"{units[y].name} + {_short(units[x].name)}", units[y].kind)
            children[nid] = children[y] + children[x]
            for c in children[nid]:
                parent[c] = nid
            parent[nid] = p
            replace_child(p, y, [nid])
            children[p].remove(x)
            for z in (x, y):
                del units[z], children[z], parent[z]
            merged.update({x, y})
            proposals.append(Proposal("Gộp", depth, [x, y], [f, st.fanout[y]], [len(children[nid])], [nid],
                                      f"{f} < TB − {k:g}σ = {_vn(lo)}; gộp với đơn vị cùng cha nhỏ nhất", "cùng cha"))
    return proposals, _build(tree.root, units, children)


def threshold_sensitivity(tree, taus, ks):
    rows = []
    base = {s.depth: s for s in fanout_stats(tree)}
    for k in ks:
        for tau in taus:
            props, new_tree = propose(tree, tau, k)
            after = {s.depth: s for s in fanout_stats(new_tree)}
            uneven = [d for d, s in base.items() if s.cv > tau]
            rows.append({
                "tau": tau, "k": k, "uneven_levels": uneven,
                "splits": sum(1 for p in props if p.action == "Tách"),
                "merges": sum(1 for p in props if p.action == "Gộp"),
                "internal_after": len(new_tree.internals()),
                "cv_after": {d: after[d].cv for d in after},
                "max_cv_after": max(s.cv for s in after.values()),
            })
    return rows
