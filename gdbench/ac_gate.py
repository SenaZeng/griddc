"""交流题选母线的门禁，全部判断集中在这里，汇总和选址都调用同一个函数。

规则于 2026-11-28 冻结（已看到 22 条母线的物理计算结果、未看到其余 17 条、未调用任何模型）：
  1. 完整交流 C：预定的初值全部得到经独立校验的合规方案，且容量为正。
  2. 对照 B（放开电压和无功运行限额）经独立校验器按放宽规则确认；(B − C) / B 不低于 5%。
  3. C 在各初值之间的相对差不超过 1%。
  4. C 的最好方案里，至少有一项母线电压或机组无功约束贴着限额（离限额不超过 BIND_GAP 个归一化单位）。
  通过 1–4 的母线按 (B − C) / B 从大到小排序，相同时按母线索引从小到大。
  排在最前的母线还须通过两项复核才最终采用（由 ac_candidate.py 完成）：第二种求解办法复核 C；
  只放开电压、只放开无功的对照表明确有一类约束在限制容量。
判断一律用完整精度，四舍五入只用于显示。
"""
MIN_DROP, MAX_SPREAD, BIND_GAP = 0.05, 0.01, 0.5


def is_vq(label: str) -> bool:
    return label.startswith("V@") or label.startswith("Q@")


def evaluate(rec: dict) -> dict:
    """rec 是一条母线的筛选记录（ac_screen.py 或 ac_recheck.py 写出的）。"""
    c_runs, b_runs = rec["C"]["runs"], rec["B"]["runs"]
    c_ok = [r for r in c_runs if r["ok"]]
    b_ok = [r for r in b_runs if r["ok"]]
    c = max((r["dc_mw"] for r in c_ok), default=None)
    b = max((r["dc_mw"] for r in b_ok), default=None)
    drop = None if (b is None or c is None or b <= 0) else (b - c) / b
    spread = None if len(c_ok) < 2 or not c else (c - min(r["dc_mw"] for r in c_ok)) / c
    best = next((r for r in c_ok if r["dc_mw"] == c), None)
    vq_binding = [f"{n[1]}:{n[2]}" for n in (best["binding"] if best else []) if n[0] <= BIND_GAP and is_vq(n[2])]
    gates = dict(
        g1_c_all_starts_feasible_and_positive=len(c_ok) == len(c_runs) and c is not None and c > 0,
        g2_drop_at_least_5pct=drop is not None and drop >= MIN_DROP,
        g3_c_stable=spread is not None and spread <= MAX_SPREAD,
        g4_vq_constraint_binding=len(vq_binding) > 0,
    )
    return dict(bus=rec["bus"], A=rec.get("A_dc_mw"), B=b, C=c, drop=drop, spread=spread, c_planned=len(c_runs), c_feasible=len(c_ok),
                b_planned=len(b_runs), b_feasible=len(b_ok), vq_binding=vq_binding,
                binding=[f"{n[1]}:{n[2]}" for n in (best["binding"][:4] if best else [])], gates=gates, passed=all(gates.values()))


def rank(records: list) -> list:
    ev = [evaluate(r) for r in records]
    return sorted([e for e in ev if e["passed"]], key=lambda e: (-e["drop"], e["bus"])), ev
