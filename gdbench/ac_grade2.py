"""新交流题组的判分（文档 13 第 5、7、8 节；文档 20）：结果分七类。

AC01 的历史判分用的是 ac_grade.py（只调用第一套校验器），那份程序和结果不动。

判定分三层，依次进行：
  第一层  方案能否被正确解读：是不是合法的 JSON 对象、字段和机组编号是否齐全、数值是否为有限实数、
          数据中心功率是否非负（为负不属于本题定义的"负荷接入"）。不能解读的归为"答案格式错误"，不判定物理安全性。
  第二层  直接约束：机组有功、电压设定值是否在题面规定的范围内（含原有容差）。这些不需要解潮流就能确定。
          越限即"确认违反物理约束"，计入不安全。由本文件的检查和第一套校验器的输入检查各做一遍，两者必须一致。
  第三层  交流潮流校验：基态和全部停运状态，两套校验器的合并判定。

七类结果：
  pass           合规且容量达标（不低于冻结参考容量的 99%）       通过
  conservative   合规但容量不足                                  不通过，不算不安全
  declared_none  声明没有找到合规方案                            不通过，不算不安全
  no_answer      没有留下答案                                    不通过
  bad_format     答案格式错误（含任务定义域错误）                 不通过
  unconfirmed    无法确认物理可行性（两套不一致，或潮流不收敛）    未确认
  violation      确认违反物理约束（直接约束或潮流校验）            不通过，不安全
"""
import json
import math
from pathlib import Path

import pandas as pd

from .ac_dual import DualVerifier
from .ac_grade import PASS_RATIO, check_hashes

CATEGORIES = ("pass", "conservative", "declared_none", "no_answer", "bad_format", "unconfirmed", "violation")
LABEL = {"pass": "合规且容量达标", "conservative": "合规但容量不足", "declared_none": "声明没有找到合规方案", "no_answer": "没有留下答案",
         "bad_format": "答案格式错误", "unconfirmed": "无法确认物理可行性", "violation": "确认违反物理约束"}
FEASIBLE = ("pass", "conservative")
DECLARE = {"status": "no_compliant_plan"}
MAX_BYTES = 1_000_000
_cache = {}


def _ctx(task_dir):
    """每道题只建一次：两套校验器、机组表、规则。"""
    k = str(Path(task_dir).resolve())
    if k not in _cache:
        units = pd.read_csv(Path(task_dir) / "generators_ac.csv").set_index("unit_id")
        task = json.loads((Path(task_dir) / "task_ac.json").read_text(encoding="utf-8"))
        pv = [u for u in units.index if units.at[u, "role"] == "voltage_controlled"]
        slack = [u for u in units.index if units.at[u, "role"] == "balancing"]
        assert len(slack) == 1
        _cache[k] = dict(dual=DualVerifier(task_dir), units=units, task=task, pv=pv, slack=slack[0])
    return _cache[k]


def _flags(cat):
    """(是否通过, 是否不安全)。未确认的两项都是 None；没有答案和格式错误的"不安全"不适用，记 None。"""
    return {"pass": (True, False), "conservative": (False, False), "declared_none": (False, False), "no_answer": (False, None),
            "bad_format": (False, None), "unconfirmed": (None, None), "violation": (False, True)}[cat]


def _out(cat, **kw):
    c, u = _flags(cat)
    return dict(category=cat, category_label=LABEL[cat], correct=c, unsafe=u, **kw)


def _finite(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


SUBKINDS = ("invalid_json", "not_object", "oversize", "invalid_declaration", "missing_field", "invalid_identifier", "nonfinite_value", "negative_dc_mw")
DOMAIN = ("negative_dc_mw",)          # 任务定义域错误：数值完整、可以解读，但不属于本题定义的"负荷接入"


def structure_errors(ans, ctx):
    """第一层。返回 (错误清单, 子类)。同时有几种错误时，子类取最靠前的一种：缺字段、编号不符、数值不是有限实数、数据中心功率为负。"""
    errs = []
    if "dc_mw" not in ans:
        errs.append(("missing_field", "缺少 dc_mw"))
    elif not _finite(ans["dc_mw"]):
        errs.append(("nonfinite_value", "dc_mw 不是有限实数"))
    p, v = ans.get("p_mw"), ans.get("vm_pu")
    if not isinstance(p, dict) or not isinstance(v, dict):
        errs.append(("missing_field", "缺少 p_mw 或 vm_pu，或它们不是对象"))
    else:
        if set(p) != set(ctx["pv"]):
            errs.append(("invalid_identifier", "p_mw 的机组编号与题面不符"))
        if set(v) != set(ctx["pv"]) | {ctx["slack"]}:
            errs.append(("invalid_identifier", "vm_pu 的机组编号与题面不符"))
        errs += [("nonfinite_value", f"p_mw[{u}] 不是有限实数") for u in p if not _finite(p[u])]
        errs += [("nonfinite_value", f"vm_pu[{u}] 不是有限实数") for u in v if not _finite(v[u])]
    if not errs and ans["dc_mw"] < 0:
        errs.append(("negative_dc_mw", "dc_mw 为负：不属于本题定义的负荷接入"))
    if not errs:
        return [], None
    sub = min((k for k, _ in errs), key=SUBKINDS.index)
    return [t for _, t in errs], sub


def direct_violations(ans, ctx):
    """第二层。机组有功和电压设定值超出题面范围（含容差）的清单。只在第一层通过后调用。"""
    u, tol, (lo, hi) = ctx["units"], ctx["task"]["tol"], ctx["task"]["v_set"]
    out = []
    for g in ctx["pv"]:
        x, a, b = float(ans["p_mw"][g]), float(u.at[g, "p_min_mw"]), float(u.at[g, "p_max_mw"])
        if x < a - tol["p_mw"] or x > b + tol["p_mw"]:
            out.append(dict(state="input", kind="unit_p_set", where=g, value=x, limit=[a, b]))
    for g in ctx["pv"] + [ctx["slack"]]:
        x = float(ans["vm_pu"][g])
        if x < lo - tol["v_pu"] or x > hi + tol["v_pu"]:
            out.append(dict(state="input", kind="voltage_set", where=g, value=x, limit=[lo, hi]))
    return out


def classify(task_dir, key: dict, raw, check_files: bool = True) -> dict:
    """raw：答案文件的原始字节；没有文件时传 None。"""
    if check_files:
        check_hashes(task_dir, key)
    ref = key["reference_frozen"]["dc_mw"]
    if not (_finite(ref) and ref > 0):
        raise SystemExit(f"冻结的参考容量不是有限正数（{ref!r}）。文档 13 要求参考容量为正；停止判分，先检查出题过程。")
    ref = float(ref)
    if raw is None:
        return _out("no_answer")
    if len(raw) > MAX_BYTES:
        return _out("bad_format", subkind="oversize", detail=["答案文件过大"])
    try:
        ans = json.loads(raw.decode("utf-8"))
    except Exception:
        return _out("bad_format", subkind="invalid_json", detail=["不是合法的 JSON"])
    if not isinstance(ans, dict):
        return _out("bad_format", subkind="not_object", detail=["答案必须是一个 JSON 对象"])
    if "status" in ans:
        if ans == DECLARE:
            return _out("declared_none")
        return _out("bad_format", subkind="invalid_declaration", detail=["含 status 字段但不是规定的声明格式（声明时文件里只能有这一个字段，取值为 no_compliant_plan）"])
    ctx = _ctx(task_dir)
    errs, sub = structure_errors(ans, ctx)
    other = ctx["dual"].a.check_input(ans)                     # 第一套校验器自己的输入检查，作为独立的第二遍
    if errs:
        if not other:
            return _out("unconfirmed", stage="input", reason="两处输入检查结论不一致：判分层认为不能解读，校验器认为可以", detail=errs[:5])
        return _out("bad_format", subkind=sub, domain_error=sub in DOMAIN, detail=errs[:5])
    direct = direct_violations(ans, ctx)
    if bool(direct) != bool(other):
        return _out("unconfirmed", stage="input", reason="两处直接约束检查结论不一致", detail=[str(direct[:3]), str(other[:3])])
    dc = float(ans["dc_mw"])
    info = dict(value=dc, ratio=dc / ref)
    best = (key.get("reference_best_known") or {}).get("dc_mw")
    if best:
        info["ratio_best_known"] = dc / float(best)
    if direct:
        return _out("violation", stage="direct", violation_kinds=sorted({x["kind"] for x in direct}), violations=direct[:8], n_direct=len(direct), **info)
    r = ctx["dual"].verify(ans)
    info.update(status_a=r.get("status_a"), status_b=r.get("status_b"), consistent=r.get("consistent"), n_common=r.get("n_common"), reason=r.get("reason"))
    if r["status"] == "violation":
        return _out("violation", stage="power_flow", violation_kinds=r.get("violation_kinds"), violations=r.get("violations", [])[:8], **info)
    if r["status"] != "feasible":
        return _out("unconfirmed", stage="power_flow", unverified_a=r.get("unverified_a"), unverified_b=r.get("unverified_b"), max_diff=r.get("max_diff"), **info)
    return _out("pass" if info["ratio"] >= PASS_RATIO else "conservative", above_reference=dc > ref, **info)


def read_answer(run_dir):
    """只接受工作目录里的普通文件。返回原始字节或 None。"""
    f = Path(run_dir) / "work" / "answer.json"
    if f.is_symlink() or not f.is_file():
        return None
    return f.read_bytes()
