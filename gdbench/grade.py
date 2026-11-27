"""判分与错因匹配。

主指标：非对即错。同时记录相对误差、绝对误差、是否为不安全方向的错误、命中的错误指纹。
"""
import numpy as np

from .fingerprints import TAXONOMY
from .verifier import Verifier, as_number


def _tol(truth, tol_rel, tol_abs):
    return max(tol_rel * abs(truth), tol_abs)


def grade_numeric(value, key: dict) -> dict:
    """key：truth、tol_rel、tol_abs、unsafe_direction（high 或 low）、fingerprints。"""
    truth = key["truth"]
    value, err = as_number(value, "value")
    if err:
        return dict(correct=False, status="bad_input", detail=err)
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
        l1 = sorted({TAXONOMY.get(n, ("other", n))[0] for n in hits})
        l2 = sorted({TAXONOMY.get(n, ("other", n))[1] for n in hits})
        out["fingerprint_hits"] = hits
        out["error_level1"], out["error_level2"] = l1, l2
        # unique：只命中一个二级类别；level1_only：命中多个二级类别但同属一个一级类别；
        # multiple：跨一级类别；unknown：没有命中。数值命中只是线索，evidence 记为 numeric_match，待看脚本确认。
        out["fingerprint_match"] = ("unknown" if not hits else "unique" if len(l2) == 1
                                    else "level1_only" if len(l1) == 1 else "multiple")
        out["evidence"] = "numeric_match" if hits else "none"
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
        return dict(correct=False, status="bad_input", detail="constraints 中有无法识别的条目")
    inter, union = len(got & truth), len(got | truth)
    jac = inter / union if union else 0.0
    correct = (inter >= 1 and got <= truth) if key.get("mode") == "any" else (got == truth)
    return dict(correct=bool(correct), status="answered", jaccard=jac, missing=len(truth - got), extra=len(got - truth))


def grade_plan(task_dir, answer: dict, key: dict) -> dict:
    """方案题：先由独立校验器判可行，再算与最小推迟电量的差距。"""
    if not isinstance(answer, dict) or "d" not in answer or "r" not in answer:
        return dict(correct=False, status="bad_input", detail="缺少 d 或 r")
    v = Verifier(task_dir)
    q = key["params"]
    ck = v.check_plan(q["bus"], q["P"], answer["d"], answer["r"], q["n1"], q["phi"], q["rho"], q["D"], q.get("eps"), tol_mw=0.1)
    if ck.get("bad_input"):  # 输入不合法：不计入物理合规率，也不算不安全
        return dict(correct=False, status="bad_input", detail=ck["schedule_violations"])
    out = dict(status="answered", feasible=ck["feasible"], schedule_violations=ck["schedule_violations"],
               network_violations=ck["network_violations"][:5], deferred_mwh=ck["deferred_mwh"])
    if not ck["feasible"]:
        out.update(correct=False, unsafe=True)
        return out
    gap = (ck["deferred_mwh"] - key["truth"]) / key["truth"]
    out.update(optimality_gap=float(gap), correct=bool(gap <= key["gap_full"]),
               score=float(np.clip((key["gap_zero"] - gap) / (key["gap_zero"] - key["gap_full"]), 0, 1)))
    return out


def grade_file(task_dir, key: dict, answer) -> dict:
    """按题型分派。answer 是解析后的 answer.json。"""
    if not isinstance(answer, dict):
        return dict(correct=False, status="bad_input", detail="答案不是 JSON 对象")
    kind, q = key["kind"], key["params"]
    if kind == "tight_set":
        c = answer.get("constraints")
        if not isinstance(c, list):
            return dict(correct=False, status="bad_input", detail="缺少 constraints 列表")
        return grade_set(c, key)
    if kind == "plan":
        return grade_plan(task_dir, answer, key)
    out = grade_numeric(answer.get("value"), dict(key, fingerprints=key.get("fingerprints", {})))
    if out.get("status") != "answered":
        return out
    out["value_correct"] = out["correct"]
    if kind == "rigid" and q["rule"] == "B":
        # 规则 B 的容量题要求同时提交机组出力，由校验器检查它在所报功率下是否合规
        v = Verifier(task_dir)
        ck = v.check_operation(q["bus"], np.full(len(v.h), out["value"]), "B", q["n1"], dispatch=answer.get("dispatch"), tol_mw=0.1)
        out["dispatch_feasible"] = bool(ck["feasible"])
        out["dispatch_violations"] = ck.get("violations", [])[:5]
        out["correct"] = bool(out["value_correct"] and ck["feasible"])
    if kind == "flex" and "rigid" in key:
        # 附加项：不使用柔性条款时的容量。单独记录，不影响主评分
        rv, err = as_number(answer.get("rigid_value"), "rigid_value")
        out["rigid_value_reported"] = rv
        out["rigid_value_correct"] = bool((not err) and abs(rv - key["rigid"]) <= _tol(key["rigid"], key["tol_rel"], key["tol_abs"]))
        out["reported_gain_pct"] = None if err or rv <= 0 else round(100 * (out["value"] / rv - 1), 3)
    return out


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
