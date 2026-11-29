"""基础审计（文档 16 第三关）用的小算例：答案能用纸笔公式算出来。

这里只有两类东西：
1. 把一个极小的电网写成题目目录（格式与正式题目完全相同，校验器和参考解程序照常读取）；
2. 这些小电网的解析公式。公式只用到欧姆定律和功率平衡，不调用本项目的任何潮流、校验或优化代码，
   也不调用 pandapower 的计算函数（pandapower 只用来把元件表写成 network.json）。

本文件不参与出题和判分。
"""
import json
import math
from pathlib import Path

import pandapower as pp

from .ac_instance import RULES

SBASE = 100.0


def _write_ac(out, net, bus, branches, slack, rules=None, gens=()):
    """branches: [(编号, 首端, 末端, 正常限额, 事故后限额)]；slack: (p_min, p_max, q_min, q_max)。"""
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    pp.to_json(net, str(out / "network.json"))
    rows = ["branch_id,from_bus,to_bus,normal_mva,emergency_mva"] + [f"{b},{f},{t},{n:.6f},{e:.6f}" for b, f, t, n, e in branches]
    (out / "limits_ac.csv").write_text("\n".join(rows) + "\n", encoding="utf-8")
    rows = ["unit_id,bus,matpower_bus,role,p_min_mw,p_max_mw,q_min_mvar,q_max_mvar"]
    rows += [f"gen_{i},{b},{b + 1},voltage_controlled,{a:g},{c:g},{d:g},{e:g}" for i, (b, a, c, d, e) in enumerate(gens)]
    rows.append(f"ext_grid_0,0,1,balancing,{slack[0]:g},{slack[1]:g},{slack[2]:g},{slack[3]:g}")
    (out / "generators_ac.csv").write_text("\n".join(rows) + "\n", encoding="utf-8")
    task = dict(task_id="AUDIT", bus=int(bus), **dict(RULES, load_level=1.0, **(rules or {})))
    (out / "task_ac.json").write_text(json.dumps(task, ensure_ascii=False, indent=1), encoding="utf-8")
    return task


# ---------- 算例一：平衡机经两回相同的线路带一个负荷 ----------
def two_bus(out, r_pu=0.01, x_pu=0.10, b_pu=0.0, n_lines=2, normal=900.0, emerg=1080.0,
            slack=(0.0, 5000.0, -5000.0, 5000.0), vn=345.0, rules=None, with_unit=False, unit_q=(-9000.0, 9000.0)):
    """母线 0 是平衡机，母线 1 接数据中心。每回线路的标幺阻抗为 r_pu + j·x_pu，充电电纳为 b_pu（基准 100 MVA）。
    线路电流限额按给定的正常限额（MVA）折算，写进网络文件（参考解程序从网络文件读限额），同时写进 limits_ac.csv。"""
    zb = vn * vn / SBASE
    net = pp.create_empty_network(sn_mva=SBASE, f_hz=60.0)
    b0 = pp.create_bus(net, vn_kv=vn)
    b1 = pp.create_bus(net, vn_kv=vn)
    pp.create_ext_grid(net, b0, vm_pu=1.0, min_p_mw=slack[0], max_p_mw=slack[1], min_q_mvar=slack[2], max_q_mvar=slack[3])
    c_nf = b_pu / zb / (2 * math.pi * 60.0) * 1e9
    for _ in range(n_lines):
        pp.create_line_from_parameters(net, b0, b1, length_km=1.0, r_ohm_per_km=r_pu * zb, x_ohm_per_km=x_pu * zb,
                                       c_nf_per_km=c_nf, max_i_ka=normal / (math.sqrt(3) * vn))
    br = [(f"line_{i}", 0, 1, normal, emerg) for i in range(n_lines)]
    r = dict(emerg_factor=emerg / normal, **(rules or {}))
    gens = ()
    if with_unit:
        # 参考解程序要求网络里至少有一台电压控制机组和一台变压器。这里加一台有功恒为 0 的机组，经无损变压器接到母线 0。
        # 母线 0 的电压由平衡机固定，所以这一支与负荷那一支互不影响：机组无功 = V2·(V2 − E)/X，流进母线 0 的无功 = E·(V2 − E)/X。
        b2 = pp.create_bus(net, vn_kv=20.0)
        pp.create_gen(net, b2, p_mw=0.0, vm_pu=1.0, min_p_mw=0.0, max_p_mw=0.0, min_q_mvar=unit_q[0], max_q_mvar=unit_q[1])
        pp.create_transformer_from_parameters(net, b0, b2, sn_mva=1000.0, vn_hv_kv=vn, vn_lv_kv=20.0, vk_percent=10.0, vkr_percent=0.0,
                                              pfe_kw=0.0, i0_percent=0.0)
        br.append(("trafo_0", 0, 2, 1000.0, 1000.0 * emerg / normal))
        gens = ((2, 0.0, 0.0, unit_q[0], unit_q[1]),)
    return _write_ac(out, net, 1, br, slack, r, gens)


def series_solution(E, R, X, P, Q):
    """电压为 E 的电源经阻抗 R + jX 向功率为 P + jQ 的恒功率负荷供电（全部为标幺值）。
    以负荷电压 V 为参考：E = V + (R + jX)(P − jQ)/V，两边取模平方得 V⁴ + (2a − E²)V² + |Z|²|S|² = 0，a = RP + XQ。
    取电压较高的那个根。返回 dict(v, p_send, q_send, s_send, s_recv, i)；无解（超过最大可送功率）返回 None。"""
    a, z2s2 = R * P + X * Q, (R * R + X * X) * (P * P + Q * Q)
    disc = (E * E - 2 * a) ** 2 - 4 * z2s2
    if disc < 0:
        return None
    v = math.sqrt((E * E - 2 * a + math.sqrt(disc)) / 2)
    i2 = (P * P + Q * Q) / (v * v)
    return dict(v=v, p_send=P + R * i2, q_send=Q + X * i2, s_send=E * math.sqrt(i2), s_recv=math.hypot(P, Q), i=math.sqrt(i2))


def p_at_voltage(E, R, X, tan, V):
    """上式反过来：负荷电压恰为 V 时的有功 P（无功为 P·tan）。关于 P 的一元二次方程，取正根。"""
    k, z2 = R + X * tan, (R * R + X * X) * (1 + tan * tan)
    return (-k * V * V + math.sqrt(k * k * V ** 4 + z2 * V * V * (E * E - V * V))) / z2


def bisect(f, lo, hi, n=200):
    """f 单调增、f(lo) < 0 < f(hi) 时求零点。"""
    for _ in range(n):
        mid = 0.5 * (lo + hi)
        lo, hi = (mid, hi) if f(mid) < 0 else (lo, mid)
    return 0.5 * (lo + hi)


UNIT_X = 0.10 * SBASE / 1000.0          # with_unit=True 时那台变压器的标幺电抗（基准 100 MVA）


def unit_q(v2, E):
    """with_unit=True 时机组发出的无功（Mvar）：有功为 0、变压器无损，两端电压同相，Q = V2·(V2 − E)/X。"""
    return v2 * (v2 - E) / UNIT_X * SBASE


def two_bus_capacity(task, r_pu, x_pu, normal, emerg, slack, E=None, margin=0.0):
    """两回线算例的最大容量（MW）及起作用的约束。电源电压取设定值上限（电压越高，负荷电压越高、电流越小，各约束都更松）。
    基态：两回并联，阻抗减半；停运一回：阻抗为单回。逐条约束各自求出允许的最大 P，取最小者。
    margin 是参考解程序留的缓冲（电压按 0.01 标幺、功率按 1 MVA 归一），用于和程序结果严格比较；取 0 即为真实边界。"""
    E = (task["v_set"][1] - 0.01 * margin) if E is None else E
    tan = math.tan(math.acos(task["pf"]))
    cand = {}
    for state, (R, X), vlim, slim in (("base", (r_pu / 2, x_pu / 2), task["v_base"][0], normal),
                                      ("outage", (r_pu, x_pu), task["v_cont"][0], emerg)):
        share = 2.0 if state == "base" else 1.0
        def sol(P, R=R, X=X):
            return series_solution(E, R, X, P, P * tan)

        nose = bisect(lambda P: 1.0 if sol(P) is None else -1.0, 0.0, 100.0)   # 最大可送功率：再大就没有潮流解
        nose *= 1 - 1e-12
        v_nose = sol(nose)["v"]
        # 电压下限低于最大可送功率点的电压时，电压约束永远不会先起作用，此时的上限就是最大可送功率本身
        cand[f"voltage@{state}"] = p_at_voltage(E, R, X, tan, vlim + 0.01 * margin) if vlim + 0.01 * margin > v_nose else nose
        if vlim + 0.01 * margin <= v_nose:
            cand[f"loadability@{state}"] = nose

        def cap(f, lim):                                   # f(P) 随 P 单调增；到最大可送功率都达不到限额，就记为不起作用
            return bisect(lambda P: f(P) - lim, 0.0, nose) if f(nose) > lim else math.inf

        cand[f"branch@{state}"] = cap(lambda P: sol(P)["s_send"] / share * SBASE, slim - margin)
        cand[f"slack_p@{state}"] = cap(lambda P: sol(P)["p_send"] * SBASE, slack[1] - margin)
        cand[f"slack_q@{state}"] = cap(lambda P: sol(P)["q_send"] * SBASE, slack[3] - margin)
    name = min(cand, key=cand.get)
    return cand[name] * SBASE, name, {k: v * SBASE for k, v in cand.items()}


# ---------- 算例二：空载线路（检验充电电纳） ----------
def open_line_voltage(E, r_pu, x_pu, b_pu):
    """一回 π 型线路末端空载：末端电压 V = E / |1 + (r + jx)(jb/2)|；首端注入的无功为负（线路发出无功）。
    返回 (末端电压, 平衡机无功 Mvar, 平衡机有功 MW)。"""
    z, y2 = complex(r_pu, x_pu), complex(0.0, b_pu / 2)
    v1 = E / (1 + z * y2)
    i = E * y2 + v1 * y2                                   # 首端电流 = 首端并联支路电流 + 串联支路电流（等于末端并联支路电流）
    s = E * i.conjugate()
    return abs(v1), s.imag * SBASE, s.real * SBASE


# ---------- 算例三：带非额定变比的变压器 ----------
def tap_trafo(out, sn=200.0, vk=10.0, vkr=0.5, tap_pos=2, step=2.5, normal=300.0, slack=(0.0, 5000.0, -5000.0, 5000.0)):
    """母线 0（345 kV，平衡机）经一台变压器向母线 1（138 kV）的数据中心供电。分接头在高压侧，每档 step%。"""
    net = pp.create_empty_network(sn_mva=SBASE, f_hz=60.0)
    b0 = pp.create_bus(net, vn_kv=345.0)
    b1 = pp.create_bus(net, vn_kv=138.0)
    pp.create_ext_grid(net, b0, vm_pu=1.0, min_p_mw=slack[0], max_p_mw=slack[1], min_q_mvar=slack[2], max_q_mvar=slack[3])
    pp.create_transformer_from_parameters(net, b0, b1, sn_mva=sn, vn_hv_kv=345.0, vn_lv_kv=138.0, vk_percent=vk, vkr_percent=vkr,
                                          pfe_kw=0.0, i0_percent=0.0, shift_degree=0.0, tap_side="hv", tap_neutral=0, tap_min=-4,
                                          tap_max=4, tap_step_percent=step, tap_pos=tap_pos, tap_changer_type="Ratio")
    return _write_ac(out, net, 1, [("trafo_0", 0, 1, normal, normal * 1.2)], slack)


def tap_trafo_solution(E, P, Q, sn=200.0, vk=10.0, vkr=0.5, tap_pos=2, step=2.5):
    """理想变比 t:1 接在高压侧，短路阻抗归算到低压侧：低压侧看到的电源电压是 E/t，其后是阻抗 z。
    z = (vkr + j·sqrt(vk² − vkr²))/100 × (100/sn)。理想变压器不改变功率，所以高压端功率 = 负荷 + 阻抗损耗。"""
    t = 1 + tap_pos * step / 100
    k = SBASE / sn
    R, X = vkr / 100 * k, math.sqrt(vk * vk - vkr * vkr) / 100 * k
    s = series_solution(E / t, R, X, P, Q)
    s["s_send"] = math.hypot(s["p_send"], s["q_send"])
    return s


# ---------- 算例四：三母线直流潮流 ----------
def three_bus_dc(out, x=(0.10, 0.20, 0.25), normal=(150.0, 150.0, 150.0), emerg=(200.0, 200.0, 200.0),
                 gmax=(400.0, 200.0), load=(0.0, 60.0, 90.0), h=(1.0,), vn=230.0):
    """三条母线 0、1、2，三条线路：line_0 连 0-1，line_1 连 0-2，line_2 连 1-2，标幺电抗依次为 x。
    母线 0 是平衡机（最大出力 gmax[0]），母线 1 有一台机组（最大出力 gmax[1]）。load 是各母线的峰值负荷。"""
    import csv
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    zb = vn * vn / SBASE
    net = pp.create_empty_network(sn_mva=SBASE, f_hz=60.0)
    b = [pp.create_bus(net, vn_kv=vn) for _ in range(3)]
    pp.create_ext_grid(net, b[0], vm_pu=1.0, max_p_mw=gmax[0], min_p_mw=0.0)
    pp.create_gen(net, b[1], p_mw=0.0, vm_pu=1.0, max_p_mw=gmax[1], min_p_mw=0.0)
    ends = ((0, 1), (0, 2), (1, 2))
    for (f, t), xi in zip(ends, x):
        pp.create_line_from_parameters(net, b[f], b[t], length_km=1.0, r_ohm_per_km=1e-4 * zb, x_ohm_per_km=xi * zb, c_nf_per_km=0.0, max_i_ka=10.0)
    for i, p in enumerate(load):
        if p:
            pp.create_load(net, b[i], p_mw=p, q_mvar=0.0)
    pp.to_json(net, str(out / "network.json"))
    with open(out / "generators.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["gen_id", "bus", "p_max_mw"])
        w.writerows([("gen_0", 1, gmax[1]), ("ext_grid_0", 0, gmax[0])])
    with open(out / "limits.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["branch_id", "from_bus", "to_bus", "normal_mw", "emergency_mw"])
        w.writerows([(f"line_{i}", ends[i][0], ends[i][1], normal[i], emerg[i]) for i in range(3)])
    with open(out / "load_profile.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["hour", "h"])
        w.writerows((i + 1, repr(float(v))) for i, v in enumerate(h))
    (out / "task.json").write_text("{}", encoding="utf-8")


def three_bus_flows(x, w, outage=None):
    """三母线直流潮流的手算公式。w 是各母线的净流出功率（负荷减出力），母线 0 为平衡节点。
    三角形网络：从母线 0 到母线 k 送 1 MW，直达线路与绕行路径按电抗反比分流。返回三条线路的潮流（0→1、0→2、1→2 为正）。"""
    x01, x02, x12 = x
    w1, w2 = w[1], w[2]
    if outage is None:
        s = x01 + x02 + x12
        f01 = w1 * (x02 + x12) / s + w2 * x02 / s
        f02 = w1 * x01 / s + w2 * (x01 + x12) / s
        return [f01, f02, f01 - w1]
    if outage == "line_0":                                 # 只剩 0-2-1 这条链
        return [0.0, w1 + w2, -w1]
    if outage == "line_1":                                 # 只剩 0-1-2
        return [w1 + w2, 0.0, w2]
    if outage == "line_2":                                 # 两条辐射线
        return [w1, w2, 0.0]
    raise ValueError(outage)


def three_bus_capacity(x, normal, emerg, gmax, load, bus, n1=True, h=1.0):
    """规则 A（各机组按最大出力比例分担）下，母线 bus 上的最大可接入功率，手算式的做法：
    每条线路在每个状态下的潮流都是 P 的一次函数 a + c·P，由 |a + c·P| ≤ 限额解出 P 的上限，取最小；再加发电充裕性。
    返回 (容量, 起作用的约束)。"""
    G = gmax[0] + gmax[1]

    def withdraw(P):
        ld = [h * v for v in load]
        ld[bus] += P
        tot = sum(ld)
        return [ld[0] - tot * gmax[0] / G, ld[1] - tot * gmax[1] / G, ld[2]]

    best, name = G - h * sum(load), "generation_adequacy"
    for o in [None] + (["line_0", "line_1", "line_2"] if n1 else []):
        f0, f1 = three_bus_flows(x, withdraw(0.0), o), three_bus_flows(x, withdraw(1.0), o)
        for k in range(3):
            if o == f"line_{k}":
                continue
            a, c, lim = f0[k], f1[k] - f0[k], (normal if o is None else emerg)[k]
            if abs(c) < 1e-12:
                continue
            p = (lim - a) / c if c > 0 else (-lim - a) / c
            if p < best:
                best, name = p, (f"line_{k}", o)
    return best, name
