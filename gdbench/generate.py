"""生成探底题：按题型搜索满足门禁的电网变体和母线，写出题目文件、题面和答案。

用法：python -m gdbench.generate --out bench_out --seed0 2026
题目文件在 <out>/tasks/Txx/（公开），答案和指纹在 <out>/keys/Txx.json（不公开）。
"""
import argparse
import json
import shutil
import tempfile
import time
from pathlib import Path

import numpy as np

from . import fingerprints as fpm
from . import instance, oracle, prompts, selfcheck

TOL_REL, TOL_ABS = 0.005, 0.1  # 相对 0.5% 或绝对 0.1 MW，取较宽者
SEP = 0.05  # 目标错法的答案与正确答案至少相差 5%


def variant_params(seed: int) -> dict:
    rng = np.random.default_rng(seed)
    return dict(seed=seed, load_scale=round(float(rng.uniform(0.95, 1.08)), 4),
                rating_scale=round(float(rng.uniform(0.80, 1.00)), 4), jitter=0.08)


def build(seed: int, horizon: str):
    vp = variant_params(seed)
    net, limits = instance.make_variant(**vp)
    d = tempfile.mkdtemp()
    instance.write_instance(d, net, limits, instance.horizon_profile(horizon), {})
    return d, oracle.Model(d), vp


def far(a, b, rel=SEP):
    return abs(a - b) > rel * abs(b)


def base_ok(model, bus, n1):
    hr = model.headroom(bus, "A", n1)
    hr.U(np.array([model.h.max(), model.h.min()]))
    return not hr.base_violation


# ---------- 各题型：返回 None（不合格）或 答案草稿 ----------
def cand_rigid_pair_n0(model, bus):
    if not base_ok(model, bus, False):
        return None
    a = oracle.rigid(model, bus, "A", False)["value"]
    if a < 20:
        return None
    ts, _ = oracle.tight_set(model, bus, False, a)
    if oracle.ADEQ in ts:
        return None
    b = oracle.rigid(model, bus, "B", False)["value"]
    if not far(b, a):
        return None
    fa, fb = fpm.rigid_fps(model, bus, "A", False), fpm.rigid_fps(model, bus, "B", False)
    if not far(fa["E1_slack_takes_increment"], a) or not far(fb["E2_no_generation_limit"], b):
        return None
    return [dict(kind="rigid", truth=a, fps=fa, params=dict(bus=bus, rule="A", n1=False)),
            dict(kind="rigid", truth=b, fps=fb, params=dict(bus=bus, rule="B", n1=False))]


def cand_rigid_pair_n1(model, bus):
    if not base_ok(model, bus, True):
        return None
    a = oracle.rigid(model, bus, "A", True)["value"]
    if a < 20:
        return None
    ts, _ = oracle.tight_set(model, bus, True, a)
    if oracle.ADEQ in ts or all(x[1] is None for x in ts):
        return None
    fa = fpm.rigid_fps(model, bus, "A", True)
    if not far(fa["E4_n1_normal_limits"], a) or not far(fa["E_ignore_n1"], a):
        return None
    b = oracle.rigid(model, bus, "B", True)["value"]
    if b < 20 or not far(b, a):
        return None
    fb = fpm.rigid_fps(model, bus, "B", True)
    if not far(fb["E6_corrective_n1"], b):
        return None
    return [dict(kind="rigid", truth=a, fps=fa, params=dict(bus=bus, rule="A", n1=True)),
            dict(kind="rigid", truth=b, fps=fb, params=dict(bus=bus, rule="B", n1=True))]


def cand_tight_set(model, bus):
    if not base_ok(model, bus, True):
        return None
    P = oracle.rigid(model, bus, "A", True)["value"]
    if P < 20:
        return None
    ts, rest = oracle.tight_set(model, bus, True, P)
    if len(ts) < 2 or oracle.ADEQ in ts or any(x[1] is None for x in ts) or rest >= 0.99:
        return None
    truth = sorted([list(x) for x in ts])
    return [dict(kind="tight_set", truth=truth, fps={}, mode="all", next_loading=rest,
                 params=dict(bus=bus, rule="A", n1=True, P=P))]


def cand_sensitivity(model, bus):
    if not base_ok(model, bus, True):
        return None
    P0 = oracle.rigid(model, bus, "A", True)["value"]
    if P0 < 20:
        return None
    ts, _ = oracle.tight_set(model, bus, True, P0)
    if oracle.ADEQ in ts:
        return None
    br = sorted(x[0] for x in ts)[0]
    i = model.bids.index(br)
    new = (round(model.normal[i] * 1.1, 3), round(model.emerg[i] * 1.1, 3))
    P1 = oracle.rigid(oracle.Model(model.path, {br: new}), bus, "A", True)["value"]
    # 新容量既要明显高于原容量，又要明显低于"等比例放大 10%"，这样才考得出"瓶颈转移"
    if not (1.03 <= P1 / P0 <= 1.08):
        return None
    fps = {"E_unchanged": P0, "E_scaled_10pct": P0 * 1.1,
           "E_only_normal_changed": oracle.rigid(oracle.Model(model.path, {br: (new[0], model.emerg[i])}), bus, "A", True)["value"],
           "E_only_emergency_changed": oracle.rigid(oracle.Model(model.path, {br: (model.normal[i], new[1])}), bus, "A", True)["value"]}
    return [dict(kind="sensitivity", truth=P1, fps=fps,
                 params=dict(bus=bus, rule="A", n1=True, branch=br, new_limits=list(new), P0=P0))]


def cand_offpeak(model, bus):
    if not base_ok(model, bus, False):
        return None
    rg = oracle.rigid(model, bus, "A", False)
    if rg["value"] < 20 or rg["hour"] == int(np.argmax(model.h)) + 1:
        return None
    if oracle.ADEQ in oracle.tight_set(model, bus, False, rg["value"])[0]:
        return None
    fps = fpm.rigid_fps(model, bus, "A", False)
    if not far(fps["E3_peak_hour_only"], rg["value"]):
        return None
    return [dict(kind="rigid", truth=rg["value"], fps=fps, binding_hour=rg["hour"], params=dict(bus=bus, rule="A", n1=False))]


def _flex(model, bus, n1, phi, rho, D, eps=None):
    if not base_ok(model, bus, n1):
        return None
    f = oracle.flexible(model, bus, "A", n1, phi, rho, D, eps)
    return f if f["rigid"] >= 20 else None


def cand_flex_gain(phi, rho, D):
    def fn(model, bus):
        f = _flex(model, bus, False, phi, rho, D)
        if f is None or f["value"] < 1.05 * f["rigid"]:
            return None
        fps = fpm.flex_fps(model, bus, "A", False, phi, rho, D)
        if not far(fps["E7_no_catchup"], f["value"]):
            return None
        return [dict(kind="flex", truth=f["value"], fps=fps, rigid=f["rigid"], _solution=dict(d=f["d"], r=f["r"]),
                     params=dict(bus=bus, rule="A", n1=False, phi=phi, rho=rho, D=D))]
    return fn


def cand_flex_nogain(phi, rho, D):
    def fn(model, bus):
        f = _flex(model, bus, False, phi, rho, D)
        if f is None or f["value"] > 1.01 * f["rigid"]:
            return None
        if oracle.ADEQ in oracle.tight_set(model, bus, False, f["rigid"])[0]:
            return None
        fps = fpm.flex_fps(model, bus, "A", False, phi, rho, D)
        if fps["E7_no_catchup"] < 1.2 * f["value"]:
            return None
        return [dict(kind="flex", truth=f["value"], fps=fps, rigid=f["rigid"], _solution=dict(d=f["d"], r=f["r"]),
                     params=dict(bus=bus, rule="A", n1=False, phi=phi, rho=rho, D=D))]
    return fn


def cand_flex_budget(phi, rho, D, eps_list):
    def fn(model, bus):
        free = _flex(model, bus, False, phi, rho, D)
        if free is None or free["value"] < 1.05 * free["rigid"]:
            return None
        for eps in eps_list:
            f = oracle.flexible(model, bus, "A", False, phi, rho, D, eps)
            if f["value"] >= 1.05 * f["rigid"] and far(free["value"], f["value"], 0.02):
                fps = fpm.flex_fps(model, bus, "A", False, phi, rho, D, eps)
                return [dict(kind="flex", truth=f["value"], fps=fps, rigid=f["rigid"], _solution=dict(d=f["d"], r=f["r"]),
                             params=dict(bus=bus, rule="A", n1=False, phi=phi, rho=rho, D=D, eps=eps))]
        return None
    return fn


def cand_plan(phi, rho, D):
    def fn(model, bus):
        f = _flex(model, bus, True, phi, rho, D)
        if f is None or f["value"] < 1.05 * f["rigid"]:
            return None
        P = round(f["rigid"] + 0.6 * (f["value"] - f["rigid"]), 1)
        s = oracle.flex_lp(f["U"], phi, rho, D, None, mode="min_defer", P=P)
        if s["status"] != 0 or s["deferred_mwh"] < 1.0:
            return None
        return [dict(kind="plan", truth=s["deferred_mwh"], fps={}, rigid=f["rigid"], flex_capacity=f["value"],
                     _solution=dict(d=s["d"], r=s["r"]), gap_full=0.01, gap_zero=0.10,
                     params=dict(bus=bus, rule="A", n1=True, phi=phi, rho=rho, D=D, P=P))]
    return fn


def cand_minphi(phi0, rho, D):
    def fn(model, bus):
        f = _flex(model, bus, True, phi0, rho, D)
        if f is None or f["value"] < 1.05 * f["rigid"]:
            return None
        P = round(f["rigid"] + 0.6 * (f["value"] - f["rigid"]), 1)
        s = oracle.min_phi(f["U"], P, rho, D)
        if s["status"] != 0 or not (0.02 <= s["phi"] <= phi0 - 0.02):
            return None
        fps = fpm.minphi_fps(model, bus, "A", True, P, rho, D)
        if not far(fps["E7_no_catchup"], s["phi"]):
            return None
        return [dict(kind="min_phi", truth=s["phi"], fps=fps, rigid=f["rigid"], _solution=dict(d=s["d"], r=s["r"]),
                     tol_abs=0.002, unsafe_direction="low", params=dict(bus=bus, rule="A", n1=True, rho=rho, D=D, P=P))]
    return fn


# (题号列表, 时间尺度, 难度, 候选函数)
SPECS = [
    (["T01", "T02"], "S", ["L1", "L1"], cand_rigid_pair_n0),
    (["T03", "T04"], "S", ["L2", "L2"], cand_rigid_pair_n1),
    (["T05"], "S", ["L2"], cand_tight_set),
    (["T06"], "S", ["L2"], cand_sensitivity),
    (["T07"], "W", ["L1"], cand_offpeak),
    (["T08"], "D", ["L3"], cand_flex_gain(0.3, 0.15, 4)),
    (["T09"], "W", ["L3"], cand_flex_nogain(0.3, 0.15, 6)),
    (["T10"], "Y", ["L3"], cand_flex_budget(0.3, 0.15, 6, [0.0002, 0.0005, 0.001, 0.002])),
    (["T11"], "W", ["L4"], cand_plan(0.3, 0.15, 6)),
    (["T12"], "W", ["L4"], cand_minphi(0.3, 0.15, 6)),
]


def candidates(spec, seed0: int, max_seeds: int = 60):
    """逐个给出通过题型门禁的候选（电网变体 + 母线）。调用方做完自检后决定是否采用。"""
    ids, horizon, levels, fn = spec
    for k in range(max_seeds):
        seed = seed0 + 1000 * int(ids[0][1:]) + k
        d, model, vp = build(seed, horizon)
        buses = list(model.pp_bus)
        np.random.default_rng(seed).shuffle(buses)
        for bus in buses:
            got = fn(model, int(bus))
            if got:
                yield d, model, vp, got
        shutil.rmtree(d, ignore_errors=True)


def jsonable(o):
    if isinstance(o, dict):
        return {k: jsonable(v) for k, v in o.items() if not k.startswith("_")}
    if isinstance(o, (list, tuple)):
        return [jsonable(v) for v in o]
    if isinstance(o, np.ndarray):
        return [float(x) for x in o]
    if isinstance(o, (np.floating, np.integer)):
        return o.item()
    if isinstance(o, np.bool_):
        return bool(o)
    return o


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="bench_out")
    ap.add_argument("--seed0", type=int, default=2026)
    ap.add_argument("--only", nargs="*")
    a = ap.parse_args()
    out = Path(a.out)
    (out / "tasks").mkdir(parents=True, exist_ok=True)
    (out / "keys").mkdir(parents=True, exist_ok=True)
    summary = []
    failed = False
    for spec in SPECS:
        ids, horizon, levels, fn = spec
        if a.only and not set(ids) & set(a.only):
            continue
        t0 = time.time()
        accepted = None
        rejected = 0
        for tmp, model, vp, drafts in candidates(spec, a.seed0):
            staged = []
            for tid, level, dr in zip(ids, levels, drafts):
                stage = Path(tempfile.mkdtemp()) / tid
                stage.mkdir(parents=True)
                for name in ("network.json", "generators.csv", "limits.csv", "load_profile.csv"):
                    shutil.copy(Path(tmp) / name, stage)
                q = dr["params"]
                # task.json 只放题面里已经出现的参数，不放难度、题型名称等任何额外信息
                task = dict(task_id=tid, hours=len(model.h), **{k: v for k, v in q.items() if k not in ("P0",)})
                if dr["kind"] == "tight_set":
                    task.pop("P", None)
                (stage / "task.json").write_text(json.dumps(jsonable(task), ensure_ascii=False, indent=1), encoding="utf-8")
                (stage / "prompt.md").write_text(prompts.render(dict(task, kind=dr["kind"])), encoding="utf-8")
                key = dict(task_id=tid, level=level, horizon=horizon, kind=dr["kind"], truth=dr["truth"],
                           tol_rel=TOL_REL, tol_abs=dr.get("tol_abs", TOL_ABS), unsafe_direction=dr.get("unsafe_direction", "high"),
                           params=q, variant=vp, hashes=instance.file_hashes(stage))
                for extra in ("mode", "gap_full", "gap_zero", "rigid", "flex_capacity", "binding_hour", "next_loading"):
                    if extra in dr:
                        key[extra] = dr[extra]
                if dr["kind"] not in ("tight_set", "plan"):
                    key["fingerprints"] = fpm.separation(dr["truth"], dr["fps"], TOL_REL, key["tol_abs"])
                    for name, fp in key["fingerprints"].items():
                        fp["level1"], fp["level2"] = fpm.TAXONOMY.get(name, ("other", name))
                key["_solution"] = dr.get("_solution")
                key["selfcheck"] = selfcheck.check(stage, key, oracle.Model(stage))
                if dr.get("_solution") is not None:
                    key["reference_plan"] = dict(d=dr["_solution"]["d"], r=dr["_solution"]["r"])
                if dr["kind"] == "rigid" and q["rule"] == "B":
                    # 规则 B 的参考机组出力（略低于最优值处取，避免贴边）
                    m2 = oracle.Model(stage)
                    hr = oracle.rigid(m2, q["bus"], "B", q["n1"])["hr"]
                    key["reference_dispatch"] = {g: [x] for g, x in m2.unit_dispatch(hr.dispatch_at(float(m2.h[0]), dr["truth"] * (1 - 1e-7))).items()}
                staged.append((tid, level, dr, stage, key))
            if all(k["selfcheck"]["passed"] for *_, k in staged):
                accepted = staged
                break
            rejected += 1  # 自检没过的候选直接丢弃，不写入题库
            for *_, stage, _k in staged:
                shutil.rmtree(stage.parent, ignore_errors=True)
        if accepted is None:
            print(f"{ids}: 在搜索范围内没有找到既满足门禁又通过自检的变体")
            summary += [dict(task=t, status="not_found") for t in ids]
            failed = True
            continue
        for tid, level, dr, stage, key in accepted:
            tdir = out / "tasks" / tid
            if tdir.exists():
                shutil.rmtree(tdir)
            shutil.copytree(stage, tdir)
            (out / "keys" / f"{tid}.json").write_text(json.dumps(jsonable(key), ensure_ascii=False, indent=1), encoding="utf-8")
            q, vp = dr["params"], key["variant"]
            tr = f"{len(dr['truth'])} 个约束" if isinstance(dr["truth"], list) else round(dr["truth"], 4)
            print(f"{tid} [{level} {horizon}] 母线 {q['bus']} 答案 {tr} 自检通过 种子 {vp['seed']} 丢弃候选 {rejected} 个 用时 {time.time() - t0:.0f}s")
            summary.append(dict(task=tid, status="ok", rejected_candidates=rejected))
    import pandapower, scipy
    meta = dict(seed0=a.seed0, tol_rel=TOL_REL, tol_abs=TOL_ABS, tight_threshold=oracle.TIGHT, min_separation=SEP,
                versions=dict(pandapower=pandapower.__version__, scipy=scipy.__version__, numpy=np.__version__),
                tasks=summary)
    (out / "generation_summary.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    if failed:
        raise SystemExit("有题目没有生成成功，题库不完整")


if __name__ == "__main__":
    main()
