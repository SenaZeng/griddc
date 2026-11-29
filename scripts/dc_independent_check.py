"""基础审计 1.9、4.5、5.3：直流 12 题的独立复核。

本脚本不调用 gdbench 和 griddc 里的任何代码，也不用 pandapower。它做三件事：
1. 数据：电网参数直接读 MATPOWER 的 case24_ieee_rts.m（原文件的副本在 bench_tests/data/），
   与题目目录里的 network.json 无关；只从题目目录读题面给的三张表（限额、负荷曲线、题目参数）。
2. 潮流：自己建直流潮流的 B 矩阵；每个停运状态都把该支路拿掉后重新求解，不用转移系数公式。
3. 答案：按题面的文字重新写一遍求解。
   - 规则 A 的容量：每条支路在每个状态、每个小时的潮流都是 P 的一次函数，逐条解出 P 的上限取最小；
   - 规则 B 的容量：线性规划，用内点法（原程序用的是单纯形类方法）；
   - 柔性题：换一种写法的线性规划（用"积压量"一个累计变量和滑动窗口约束，原程序用两个累计变量），同样用内点法；
   - 另外做一步"再多一点就不可行"的检验：把容量固定在答案的 1.001 倍，求"限额至少要放宽多少才可行"。
     这个问题总是有解的，避开了让求解器去判定"不可行"（不同版本的求解器在这一步上可能因数值困难而给不出结论）；
     放宽量明显大于零，就确认原问题在 1.001 倍处不可行。
   - 每个线性规划依次尝试内点法、对偶单纯形法、默认算法，取第一个给出明确结论的；求解失败不当作任何结论。
然后与 key 里的参考答案比较。

用法：python scripts/dc_independent_check.py <题目根目录 bench_out> [--mfile bench_tests/data/case24_ieee_rts.m] [--only T08] [--show-values]
默认只打印相对差，不打印答案数值。
任何一题不一致，以非零状态退出。
"""
import argparse
import csv
import json
import sys
from pathlib import Path

import numpy as np
from scipy import sparse
from scipy.optimize import linprog

REL_OK = 1e-6          # 与参考答案的相对差不超过这个数算一致
SHOW = False           # 默认不打印答案数值（日志和转贴的输出里不应出现参考答案）；加 --show-values 才打印


def solve(c, **kw):
    """依次用内点法、对偶单纯形法、默认算法求解，取第一个给出明确结论的（状态 0 最优，或 2 不可行）。
    其他状态是求解失败，不能当作任何结论。返回 (结果, 用的算法)。"""
    res = None
    for m in ("highs-ipm", "highs-ds", "highs"):
        res = linprog(c, method=m, **kw)
        if res.status in (0, 2):
            return res, m
    return res, "全部失败"


# ---------- 数据 ----------
def read_matpower(path):
    src = Path(path).read_text()

    def mat(name):
        body = src[src.index(f"mpc.{name} = ["):]
        body = body[body.index("[") + 1: body.index("];")]
        return np.array([[float(x) for x in ln.split("%")[0].strip().rstrip(";").split()] for ln in body.splitlines() if ln.split("%")[0].strip().rstrip(";")])

    bus, gen, br = mat("bus"), mat("gen"), mat("branch")
    assert (bus[:, 0] == np.arange(1, len(bus) + 1)).all() and (gen[:, 7] == 1).all() and (br[:, 10] == 1).all()
    return dict(nb=len(bus), pd=bus[:, 2].copy(), gen_bus=gen[:, 0].astype(int) - 1, gen_pmax=gen[:, 8].copy(),
                f=br[:, 0].astype(int) - 1, t=br[:, 1].astype(int) - 1, x=br[:, 3].copy(), tap=np.where(br[:, 8] == 0, 1.0, br[:, 8]))


def read_task(tdir, mp):
    """返回支路限额（按 MATPOWER 支路顺序排好）、支路编号、小时系数、题目参数。限额表按"起止母线对"与原文件的支路配对。"""
    rows = list(csv.DictReader(open(tdir / "limits.csv")))
    used, order = set(), []
    for r in rows:
        pair = {int(r["from_bus"]), int(r["to_bus"])}
        k = next(i for i in range(len(mp["f"])) if i not in used and {int(mp["f"][i]), int(mp["t"][i])} == pair)
        used.add(k)
        order.append(k)
    assert len(used) == len(mp["f"]) == len(rows)
    normal, emerg, bid = np.zeros(len(rows)), np.zeros(len(rows)), [None] * len(rows)
    for r, k in zip(rows, order):
        normal[k], emerg[k], bid[k] = float(r["normal_mw"]), float(r["emergency_mw"]), r["branch_id"]
    h = np.array([float(r["h"]) for r in csv.DictReader(open(tdir / "load_profile.csv"))])
    return normal, emerg, bid, h, json.loads((tdir / "task.json").read_text(encoding="utf-8"))


# ---------- 直流潮流 ----------
class Grid:
    def __init__(self, mp):
        self.mp, self.nb, self.nl = mp, mp["nb"], len(mp["f"])
        self.b = 1.0 / (mp["x"] * mp["tap"])               # 每条支路的电纳（有变比的除以变比）
        self.states = [None] + [k for k in range(self.nl) if self._connected(k)]
        self.H = {s: self._ptdf(s) for s in self.states}    # 各状态下"母线注入 → 支路潮流"的矩阵

    def _connected(self, out):
        adj = {i: [] for i in range(self.nb)}
        for k in range(self.nl):
            if k != out:
                adj[int(self.mp["f"][k])].append(int(self.mp["t"][k]))
                adj[int(self.mp["t"][k])].append(int(self.mp["f"][k]))
        seen, todo = {0}, [0]
        while todo:
            for j in adj[todo.pop()]:
                if j not in seen:
                    seen.add(j)
                    todo.append(j)
        return len(seen) == self.nb

    def _ptdf(self, out):
        B, Bf = np.zeros((self.nb, self.nb)), np.zeros((self.nl, self.nb))
        for k in range(self.nl):
            if k == out:
                continue
            f, t, b = int(self.mp["f"][k]), int(self.mp["t"][k]), self.b[k]
            B[f, f] += b; B[t, t] += b; B[f, t] -= b; B[t, f] -= b
            Bf[k, f], Bf[k, t] = b, -b
        H = np.zeros((self.nl, self.nb))
        H[:, 1:] = Bf[:, 1:] @ np.linalg.inv(B[1:, 1:])     # 母线 0 作参考节点；注入总和为零时结果与参考节点的选法无关
        return H


class Task:
    def __init__(self, tdir, key, mp, grid):
        self.normal, self.emerg, self.bid, self.h, self.q = read_task(tdir, mp)
        self.key, self.mp, self.g = key, mp, grid
        self.load0 = mp["pd"] * key["variant"]["load_scale"]
        self.gbus = np.zeros(mp["nb"])
        np.add.at(self.gbus, mp["gen_bus"], mp["gen_pmax"])
        self.G = self.gbus.sum()

    def states(self, n1):
        return self.g.states if n1 else [None]

    def lim(self, s, override=None):
        L = (self.normal if s is None else self.emerg).copy()
        if override:
            k = self.bid.index(override[0])
            L[k] = override[1][0] if s is None else override[1][1]
        return L

    def line_coeffs(self, bus, n1, hour_scale, override=None):
        """规则 A：潮流 = a + c·P。返回 (a, c, 限额, 标签) 的列表，每个状态一组。"""
        out = []
        load = self.load0 * hour_scale
        e = np.zeros(self.mp["nb"]); e[bus] = 1.0
        inj0 = self.gbus * load.sum() / self.G - load        # P = 0 时各母线的净注入
        inj1 = self.gbus / self.G - e                        # P 每增加 1 MW 的净注入变化
        for s in self.states(n1):
            H = self.g.H[s]
            keep = np.arange(self.g.nl) != (-1 if s is None else s)
            out.append((H[keep] @ inj0, H[keep] @ inj1, self.lim(s, override)[keep], [(self.bid[k], None if s is None else self.bid[s]) for k in np.where(keep)[0]]))
        return out, load.sum()

    def cap_rule_a(self, bus, n1, hour_scale, override=None):
        groups, tot = self.line_coeffs(bus, n1, hour_scale, override)
        best, who = self.G - tot, ("generation_adequacy", None)
        for a, c, L, lab in groups:
            with np.errstate(divide="ignore", invalid="ignore"):
                p = np.where(c > 1e-12, (L - a) / c, np.where(c < -1e-12, (-L - a) / c, np.inf))
            k = int(np.argmin(p))
            if p[k] < best:
                best, who = float(p[k]), lab[k]
        return best, who

    def loadings(self, bus, n1, P, hour_scale=1.0):
        groups, _ = self.line_coeffs(bus, n1, hour_scale)
        return sorted(((float(abs(a[i] + c[i] * P) / L[i]), lab[i]) for a, c, L, lab in groups for i in range(len(a))), reverse=True)

    def cap_rule_b(self, bus, n1, fix=None):
        """规则 B 的线性规划。变量：P 和每台机组的出力。fix 给定时把 P 固定为该值，只判可行性。"""
        ng, nbus = len(self.mp["gen_pmax"]), self.mp["nb"]
        Gm = np.zeros((nbus, ng)); Gm[self.mp["gen_bus"], np.arange(ng)] = 1.0
        e = np.zeros(nbus); e[bus] = 1.0
        A, b = [], []
        for s in self.states(n1):
            H = self.g.H[s]
            keep = np.arange(self.g.nl) != (-1 if s is None else s)
            M = np.c_[-(H[keep] @ e), H[keep] @ Gm]           # 潮流 = M·[P; g] − H·负荷
            base = H[keep] @ self.load0
            L = self.lim(s)[keep]
            A += [M, -M]; b += [L + base, L - base]
        if fix is None:
            return solve(np.r_[-1.0, np.zeros(ng)], A_ub=np.vstack(A), b_ub=np.concatenate(b), A_eq=np.r_[-1.0, np.ones(ng)][None, :], b_eq=[self.load0.sum()],
                         bounds=[(0, None)] + [(0, pm) for pm in self.mp["gen_pmax"]])[0]
        # 可行性检验写成一个总是有解的问题：给所有支路限额统一放宽 σ（MW），求最小的 σ。σ 明显大于 0 就说明原问题不可行。
        A1 = np.c_[np.vstack(A), -np.ones(len(np.concatenate(b)))]
        return solve(np.r_[np.zeros(1 + ng), 1.0], A_ub=A1, b_ub=np.concatenate(b), A_eq=np.r_[-1.0, np.ones(ng), 0.0][None, :], b_eq=[self.load0.sum()],
                     bounds=[(fix, fix)] + [(0, pm) for pm in self.mp["gen_pmax"]] + [(0, None)])[0]

    def hourly_cap(self, bus, n1):
        return np.array([max(self.cap_rule_a(bus, n1, hh)[0], 0.0) for hh in self.h])


# ---------- 柔性题的线性规划（另一种写法） ----------
SLACK_MIN = 1e-3       # "再多一点就不可行"的检验：至少要把限额放宽这么多 MW 才能容纳 1.001 倍的容量，才算确认不可行


def over_note(res):
    if res.status != 0:
        return f"1.001 倍的检验求解失败（状态 {res.status}），没有结论"
    if res.fun <= SLACK_MIN:
        return "容量取 1.001 倍时几乎不需要放宽限额就可行，不能确认不可行"
    # 放宽量与答案成比例，打印它等于泄露答案，所以默认只说结论
    return "容量取 1.001 倍时确认不可行" + (f"（限额至少要放宽 {res.fun:.4f} MW）" if SHOW else "（需要放宽的限额超过 0.001 MW）")


def flex(U, rho, D, mode, phi=None, P=None, eps=None, fix_P=None):
    """变量：[主变量, d(1..T), r(1..T), B(1..T)]，B 是积压量（已推迟未补回）。
    B(t) = B(t−1) + d(t) − r(t)，B ≥ 0（不提前补），B(T) = 0（期末无积压）；
    时限：t > D 时 B(t−D) ≤ r(t−D+1) + … + r(t)（积压要在其后 D 小时内补完）。
    mode = "max_P"：主变量是 P；"min_defer"：没有主变量的作用，P 给定，最小化 Σd；"min_phi"：主变量是 φ，P 给定。"""
    T, D = len(U), int(D)
    n = 1 + 3 * T
    iz, idd, ir, iB = 0, 1, 1 + T, 1 + 2 * T
    ar = np.arange(T)
    rows, cols, vals, rhs = [], [], [], []
    nrow = 0

    def add(rr, cc, vv, bb):
        nonlocal nrow
        rows.append(np.asarray(rr) + nrow); cols.append(np.asarray(cc)); vals.append(np.asarray(vv, float)); rhs.append(np.asarray(bb, float))
        nrow += len(bb)

    one = np.ones(T)
    if mode == "max_P":
        add(np.r_[ar, ar, ar], np.r_[np.zeros(T, int) + iz, idd + ar, ir + ar], np.r_[one, -one, one], U)          # P − d + r ≤ U
        add(np.r_[ar, ar], np.r_[idd + ar, np.zeros(T, int) + iz], np.r_[one, -phi * one], np.zeros(T))           # d ≤ φP
        add(np.r_[ar, ar], np.r_[ir + ar, np.zeros(T, int) + iz], np.r_[one, -rho * one], np.zeros(T))            # r ≤ ρP
        if eps is not None:
            add(np.zeros(T + 1, int), np.r_[idd + ar, iz], np.r_[one, -eps * T], [0.0])
    else:
        add(np.r_[ar, ar], np.r_[idd + ar, ir + ar], np.r_[-one, one], U - P)
        if mode == "min_defer":
            add(ar, idd + ar, one, np.full(T, phi * P))
        else:
            add(np.r_[ar, ar], np.r_[idd + ar, np.zeros(T, int) + iz], np.r_[one, -P * one], np.zeros(T))         # d ≤ φ·P，φ 是变量
        add(ar, ir + ar, one, np.full(T, rho * P))
        if eps is not None:
            add(np.zeros(T, int), idd + ar, one, [eps * P * T])
    if T > D:                                                # 时限：B(t−D) − Σ_{k=t−D+1..t} r(k) ≤ 0
        m = T - D
        rr = np.r_[np.arange(m), np.repeat(np.arange(m), D)]
        cc = np.r_[iB + np.arange(m), ir + (np.repeat(np.arange(m), D) + 1 + np.tile(np.arange(D), m))]
        add(rr, cc, np.r_[np.ones(m), -np.ones(m * D)], np.zeros(m))
    A_ub = sparse.csr_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))), shape=(nrow, n))
    b_ub = np.concatenate(rhs)
    # 积压量的递推（等式）和期末为零
    er = np.r_[ar, ar[1:], ar, ar, T]
    ec = np.r_[iB + ar, iB + ar[:-1], idd + ar, ir + ar, iB + T - 1]
    ev = np.r_[one, -one[1:], -one, one, 1.0]
    A_eq = sparse.csr_matrix((ev, (er, ec)), shape=(T + 1, n))
    c = np.zeros(n)
    if mode == "min_defer":
        c[idd:idd + T] = 1.0
        b0 = (0, 0)
    elif mode == "min_phi":
        c[iz] = 1.0
        b0 = (0, 1)
    else:
        c[iz] = -1.0
        b0 = (fix_P, fix_P) if fix_P is not None else (0, None)
    if fix_P is None:
        return solve(c, A_ub=A_ub, b_ub=b_ub, A_eq=A_eq, b_eq=np.zeros(T + 1), bounds=[b0] + [(0, None)] * (3 * T))[0]
    # 可行性检验写成一个总是有解的问题：每小时的允许功率统一放宽 σ（MW），求最小的 σ（只用于 max_P）。
    col = sparse.csr_matrix((-np.ones(T), (np.arange(T), np.zeros(T, int))), shape=(nrow, 1))     # 前 T 行是 P − d + r ≤ U
    A1 = sparse.hstack([A_ub, col]).tocsr()
    E1 = sparse.hstack([A_eq, sparse.csr_matrix((T + 1, 1))]).tocsr()
    return solve(np.r_[np.zeros(n), 1.0], A_ub=A1, b_ub=b_ub, A_eq=E1, b_eq=np.zeros(T + 1), bounds=[b0] + [(0, None)] * (3 * T) + [(0, None)])[0]


# ---------- 逐题复核 ----------
def check(tid, tdir, key, mp, grid):
    t = Task(tdir, key, mp, grid)
    q, kind, truth = key["params"], key["kind"], key["truth"]
    bus, n1 = q["bus"], q["n1"]
    note = ""
    if kind == "tight_set":
        ld = t.loadings(bus, n1, q["P"])
        got = sorted([list(x[1]) for x in ld if x[0] >= 1 - 1e-6])
        nxt = max(x[0] for x in ld if x[0] < 1 - 1e-6)
        ok = got == sorted(truth) and abs(nxt - key["next_loading"]) < 1e-6
        return ok, (f"紧约束 {got}；其次的负载率 {nxt:.6f}（key 里 {key['next_loading']:.6f}）" if SHOW else
                    f"紧约束集合{'相同' if got == sorted(truth) else '不同'}（{len(got)} 对）；其次的负载率相差 {abs(nxt - key['next_loading']):.1e}")
    if kind == "sensitivity":
        mine, who = t.cap_rule_a(bus, n1, 1.0, override=(q["branch"], q["new_limits"]))
        p0, _ = t.cap_rule_a(bus, n1, 1.0)
        note = f"改限额前的容量相对差 {abs(p0 - q['P0']) / abs(q['P0']):.1e}" + (f"；改后起作用的约束 {who}" if SHOW else "")
        ok0 = abs(p0 - q["P0"]) <= REL_OK * abs(q["P0"])
    elif kind == "rigid" and q["rule"] == "A":
        caps = [t.cap_rule_a(bus, n1, hh) for hh in t.h]
        k = int(np.argmin([c[0] for c in caps]))
        mine, ok0 = caps[k][0], True
        note = f"起作用的约束 {caps[k][1]}，第 {k + 1} 小时" if SHOW else ""
        if "binding_hour" in key:
            ok0 = (k + 1 == key["binding_hour"]) or (k == key["binding_hour"])
            note += "起作用的小时与 key 相同" if ok0 else "起作用的小时与 key 不同"
    elif kind == "rigid":
        res = t.cap_rule_b(bus, n1)
        mine, ok0 = float(res.x[0]), res.status == 0
        over = t.cap_rule_b(bus, n1, fix=mine * 1.001)
        ok0 &= over.status == 0 and over.fun > SLACK_MIN
        note = over_note(over)
    else:
        U = t.hourly_cap(bus, n1)
        rigid = float(U.min())
        ok0 = "rigid" not in key or abs(rigid - key["rigid"]) <= REL_OK * abs(key["rigid"])
        note = ("刚性容量相对差 %.1e；" % (abs(rigid - key["rigid"]) / abs(key["rigid"]))) if "rigid" in key else ""
        if kind == "plan":
            res = flex(U, q["rho"], q["D"], "min_defer", phi=q["phi"], P=q["P"], eps=q.get("eps"))
            mine = float(res.fun)
            ok0 &= res.status == 0
        elif kind == "min_phi":
            res = flex(U, q["rho"], q["D"], "min_phi", P=q["P"], eps=q.get("eps"))
            mine = float(res.x[0])
            ok0 &= res.status == 0
        else:
            res = flex(U, q["rho"], q["D"], "max_P", phi=q["phi"], eps=q.get("eps"))
            mine = float(res.x[0])
            over = flex(U, q["rho"], q["D"], "max_P", phi=q["phi"], eps=q.get("eps"), fix_P=mine * 1.001)
            ok0 &= res.status == 0 and over.status == 0 and over.fun > SLACK_MIN
            note += over_note(over)
    rel = abs(mine - truth) / max(abs(truth), 1e-12)
    head = f"独立结果 {mine:.6f}，key 里 {truth:.6f}，" if SHOW else ""
    return bool(ok0 and rel <= REL_OK), f"{head}与参考答案的相对差 {rel:.1e}；{note}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("root")
    ap.add_argument("--mfile", default=str(Path(__file__).resolve().parents[1] / "bench_tests" / "data" / "case24_ieee_rts.m"))
    ap.add_argument("--only", default="")
    ap.add_argument("--show-values", action="store_true", help="打印答案数值。输出里会有参考答案，不要转贴或提交")
    a = ap.parse_args()
    global SHOW
    SHOW = a.show_values
    mp = read_matpower(a.mfile)
    grid = Grid(mp)
    print(f"MATPOWER 原文件：{mp['nb']} 条母线，{len(mp['f'])} 条支路，{len(mp['gen_pmax'])} 台机组；总负荷 {mp['pd'].sum():g} MW，总装机 {mp['gen_pmax'].sum():g} MW；"
          f"不造成解列的单条停运 {len(grid.states) - 1} 种")
    bad = 0
    for kf in sorted(Path(a.root, "keys").glob("T*.json")):
        tid = kf.stem
        if a.only and tid != a.only:
            continue
        key = json.loads(kf.read_text(encoding="utf-8"))
        ok, msg = check(tid, Path(a.root, "tasks", tid), key, mp, grid)
        bad += not ok
        print(f"{tid} {key['kind']:11s} {'一致' if ok else '不一致'}  {msg}", flush=True)
    print("结论：", "12 题全部一致" if bad == 0 and not a.only else ("通过" if bad == 0 else f"{bad} 题不一致"))
    if bad:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
