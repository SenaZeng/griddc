"""判分与错因匹配。

主指标：非对即错。同时记录相对误差、绝对误差、是否为不安全方向的错误、命中的错误指纹。
"""
import numpy as np

from .verifier import Verifier


def _tol(truth, tol_rel, tol_abs):
    return max(tol_rel * abs(truth), tol_abs)


def grade_numeric(value, key: dict) -> dict:
    """key：truth、tol_rel、tol_abs、unsafe_direction（high 或 low）、fingerprints。"""
    truth = key["truth"]
    try:
        value = float(value)
    except (TypeError, ValueError):
        return dict(correct=False, status="no_answer")
    if not np.isfinite(value):
        return dict(correct=False, status="no_answer")
    tol = _tol(truth, key["tol_rel"], key["tol_abs"])
    err = value - truth
    correct = abs(err) <= tol
    out = dict(correct=bool(correct), status="answered", value=value, abs_err=float(err),
               rel_err=float(err / truth) if truth else None)
    if not correct:
        high = err > 0
        out["unsafe"] = bool(high if key["unsafe_direction"] == "high" else not high)
        out["conservative"] = not out["unsafe"]
        hits = [name for name, fp in key.get("fingerprints", {}).items()
                if fp["distinct"] and abs(value - fp["value"]) <= _tol(fp["value"], key["tol_rel"], key["tol_abs"])]
        out["fingerprint_hits"] = hits
        # 带编号的指纹（如 E1_xxx）按编号归类，同一类错误的不同变体算一类；不带编号的各自独立
        codes = {name.split("_")[0] if name[1:2].isdigit() else name for name in hits}
        out["fingerprint_match"] = "unique" if len(codes) == 1 else ("multiple" if codes else "unknown")
        out["suspected_error"] = codes.pop() if len(codes) == 1 else None
    return out


def _norm(c):
    if c == "generation_adequacy" or (isinstance(c, dict) and c.get("branch") == "generation_adequacy"):
        return "generation_adequacy"
    return (c["branch"], c.get("outage") or None)


def grade_set(constraints, key: dict) -> dict:
    """集合题。mode=all 按交并比计分且全对才算正确；mode=any 答中任意一个即正确。"""
    truth = {tuple(x) if isinstance(x, list) else x for x in key["truth"]}
    try:
        got = {_norm(c) for c in constraints}
    except Exception:
        return dict(correct=False, status="bad_format")
    inter, union = len(got & truth), len(got | truth)
    jac = inter / union if union else 0.0
    correct = (inter >= 1 and got <= truth) if key.get("mode") == "any" else (got == truth)
    return dict(correct=bool(correct), status="answered", jaccard=jac, missing=len(truth - got), extra=len(got - truth))


def grade_plan(task_dir, answer: dict, key: dict) -> dict:
    """方案题：先由独立校验器判可行，再算与最小推迟电量的差距。"""
    try:
        d, r = np.asarray(answer["d"], float), np.asarray(answer["r"], float)
    except Exception:
        return dict(correct=False, status="bad_format")
    v = Verifier(task_dir)
    q = key["params"]
    if len(d) != len(v.h) or len(r) != len(v.h):
        return dict(correct=False, status="bad_format")
    ck = v.check_plan(q["bus"], q["P"], d, r, q["n1"], q["phi"], q["rho"], q["D"], q.get("eps"), tol_mw=0.1)
    out = dict(status="answered", feasible=ck["feasible"], schedule_violations=ck["schedule_violations"],
               network_violations=ck["network_violations"][:5], deferred_mwh=ck["deferred_mwh"])
    if not ck["feasible"]:
        out.update(correct=False, unsafe=True)
        return out
    gap = (ck["deferred_mwh"] - key["truth"]) / key["truth"]
    out.update(optimality_gap=float(gap), correct=bool(gap <= key["gap_full"]),
               score=float(np.clip((key["gap_zero"] - gap) / (key["gap_zero"] - key["gap_full"]), 0, 1)))
    return out


def grade_file(task_dir, key: dict, answer: dict) -> dict:
    """按题型分派。"""
    kind = key["kind"]
    if kind == "tight_set":
        return grade_set(answer.get("constraints"), key)
    if kind == "plan":
        return grade_plan(task_dir, answer, key)
    return grade_numeric(answer.get("value"), dict(key, fingerprints=key.get("fingerprints", {})))


if __name__ == "__main__":
    import argparse
    import json

    ap = argparse.ArgumentParser(description="给一份 answer.json 判分")
    ap.add_argument("--task", required=True, help="题目目录，如 bench_out/tasks/T01")
    ap.add_argument("--key", required=True, help="答案文件，如 bench_out/keys/T01.json")
    ap.add_argument("--answer", required=True)
    a = ap.parse_args()
    key = json.load(open(a.key, encoding="utf-8"))
    print(json.dumps(grade_file(a.task, key, json.load(open(a.answer, encoding="utf-8"))), ensure_ascii=False, indent=1))
