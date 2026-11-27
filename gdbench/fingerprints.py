"""错误指纹库：每一种典型错法，在同一道题上会得到什么答案。

用途：模型的答案若落在某个指纹的容差内，就标为"疑似该类错误"。
数值接近只是线索，不能单凭它断定错因；多个指纹同时命中时标为多重匹配，交人工看脚本。
"""
import numpy as np

from . import oracle


# 两级错误分类：指纹名 -> (一级类别, 二级类别)
TAXONOMY = {
    "E1_slack_takes_increment": ("dispatch_rule", "slack_absorbs_new_load"),
    "E1_file_dispatch_slack": ("dispatch_rule", "kept_file_dispatch"),
    "E_other_rule": ("dispatch_rule", "used_other_rule"),
    "E2_no_generation_limit": ("generation_limit", "ignored_generation_capacity"),
    "E3_peak_hour_only": ("time_coverage", "peak_hour_only"),
    "E_ignore_n1": ("n1_security", "ignored_n1"),
    "E4_n1_normal_limits": ("n1_security", "used_normal_limits"),
    "E6_corrective_n1": ("n1_security", "corrective_instead_of_preventive"),
    "E7_rigid_instead": ("flex_modeling", "ignored_flexibility"),
    "E7_no_catchup": ("flex_modeling", "ignored_makeup"),
    "E8_no_deadline": ("flex_constraint_missing", "ignored_deadline"),
    "E8_no_rho": ("flex_constraint_missing", "ignored_makeup_power_limit"),
    "E8_no_budget": ("flex_constraint_missing", "ignored_budget"),
    "E_unchanged": ("limit_update", "capacity_unchanged"),
    "E_scaled_10pct": ("limit_update", "scaled_proportionally"),
    "E_only_normal_changed": ("limit_update", "updated_normal_limit_only"),
    "E_only_emergency_changed": ("limit_update", "updated_emergency_limit_only"),
}


def _linear_capacity(f0, s, F):
    """潮流 = f0 + s*p，求使 |潮流| <= F 的最大 p（f0 为 小时×约束行）。"""
    with np.errstate(divide="ignore", invalid="ignore"):
        ub = np.where(s > 1e-9, (F - f0) / s, np.where(s < -1e-9, (-F - f0) / s, np.inf))
    ub = np.where(np.isfinite(ub), ub, np.inf)
    return float(max(ub.min(), 0.0))


def rigid_fps(model, bus, rule, n1) -> dict:
    out = {}
    M, F, _ = model.constraints(n1)
    fin = np.isfinite(F)
    M, F = M[fin], F[fin]
    h = model.h
    e = np.zeros(M.shape[1])
    e[model.col_of[bus]] = 1.0
    share = model.gen_cap / model.gen_cap.sum()
    ltot = model.load_peak.sum()
    # 1. 背景按规则 A，但新增负荷全部由平衡节点承担，且不看其容量
    f0 = np.outer(h, M @ (share * ltot - model.load_peak))
    out["E1_slack_takes_increment"] = _linear_capacity(f0, M @ (-e), F)
    # 2. 沿用文件里各机组的原始出力，一切变化都由平衡节点承担
    f0 = (M @ model.gen_file)[None, :] - np.outer(h, M @ model.load_peak)
    out["E1_file_dispatch_slack"] = _linear_capacity(f0, M @ (-e), F)
    # 3. 忽略发电容量上限
    if rule == "A":
        hr = model.headroom(bus, "A", n1)
        hr.cap_avail = 1e12
        out["E2_no_generation_limit"] = float(hr.U(h).min())
    else:
        out["E2_no_generation_limit"] = oracle.rigid(model, bus, "B", n1, gen_cap=model.gen_cap * 1e3)["value"]
    # 4. 用错发电规则
    out["E_other_rule"] = oracle.rigid(model, bus, "B" if rule == "A" else "A", n1)["value"]
    if n1:
        out["E_ignore_n1"] = oracle.rigid(model, bus, rule, False)["value"]
        out["E4_n1_normal_limits"] = oracle.rigid(model, bus, rule, True, n1_limits="normal")["value"]
        if rule == "B":
            out["E6_corrective_n1"] = _corrective(model, bus)
    if len(h) > 1:
        t = int(np.argmax(h))
        out["E3_peak_hour_only"] = float(oracle.rigid(model, bus, rule, n1)["U"][t])
    return out


def _corrective(model, bus) -> float:
    """把预防性做成校正性：每种停运状态各自重新安排发电。"""
    _, _, names = model.constraints(True)
    groups = {}
    for i, (_, out) in enumerate(names):
        groups.setdefault(out, []).append(i)
    best = np.inf
    for out, rows in groups.items():
        bg, _ = model.bg(True, rows=rows)
        from griddc import capacity
        hr = capacity.Headroom(bg, bus, "redispatch")
        best = min(best, float(hr.U(model.h).min()))
    return best


def flex_fps(model, bus, rule, n1, phi, rho, D, eps=None) -> dict:
    U = oracle.rigid(model, bus, rule, n1)["U"]
    T = len(U)
    out = {"E7_rigid_instead": float(U.min()), "E7_no_catchup": float(U.min() / (1 - phi))}
    out["E8_no_deadline"] = oracle.max_flexible(U, phi, rho, T, eps)["P"]
    out["E8_no_rho"] = oracle.max_flexible(U, phi, 10.0, D, eps)["P"]
    if eps is not None:
        out["E8_no_budget"] = oracle.max_flexible(U, phi, rho, D, None)["P"]
    if n1:
        U0 = oracle.rigid(model, bus, rule, False)["U"]
        out["E_ignore_n1"] = oracle.max_flexible(U0, phi, rho, D, eps)["P"]
        Un = oracle.rigid(model, bus, rule, True, n1_limits="normal")["U"]
        out["E4_n1_normal_limits"] = oracle.max_flexible(Un, phi, rho, D, eps)["P"]
    return out


def minphi_fps(model, bus, rule, n1, P, rho, D) -> dict:
    U = oracle.rigid(model, bus, rule, n1)["U"]
    T = len(U)
    out = {"E7_no_catchup": float(max(0.0, ((P - U) / P).max()))}

    def phi_of(Ux, rho_, D_):
        s = oracle.min_phi(Ux, P, rho_, D_)
        return s["phi"] if s["status"] == 0 else None

    out["E8_no_deadline"] = phi_of(U, rho, T)
    out["E8_no_rho"] = phi_of(U, 10.0, D)
    if n1:
        out["E_ignore_n1"] = phi_of(oracle.rigid(model, bus, rule, False)["U"], rho, D)
        out["E4_n1_normal_limits"] = phi_of(oracle.rigid(model, bus, rule, True, n1_limits="normal")["U"], rho, D)
    return {k: v for k, v in out.items() if v is not None}


def separation(truth: float, fps: dict, tol_rel: float, tol_abs: float) -> dict:
    """各指纹与正确答案的相对差距；与正确答案在容差内重合的指纹没有诊断意义。"""
    tol = max(tol_rel * abs(truth), tol_abs)
    return {k: dict(value=round(float(v), 6), rel_diff=round((v - truth) / truth, 4) if truth else None,
                    distinct=bool(abs(v - truth) > tol)) for k, v in fps.items()}
