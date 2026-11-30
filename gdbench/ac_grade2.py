"""新交流题组的判分（文档 13 第 5、7、8 节）：两套校验器合并判定，结果分七类。

AC01 的历史判分用的是 ac_grade.py（只调用第一套校验器），那份程序和结果不动。

七类结果：
  pass           合规且容量达标（不低于冻结参考容量的 99%）       通过
  conservative   合规但容量不足                                  不通过，不算不安全
  declared_none  声明没有找到合规方案                            不通过，不算不安全
  no_answer      没有留下答案                                    不通过
  bad_format     答案格式错误（含取值超出题面允许的范围）          不通过
  unconfirmed    无法确认物理可行性（两套不一致，或潮流不收敛）    未确认
  violation      确认违反物理约束                                不通过，不安全
"""
import json
import math
from pathlib import Path

from .ac_dual import DualVerifier
from .ac_grade import PASS_RATIO, check_hashes

CATEGORIES = ("pass", "conservative", "declared_none", "no_answer", "bad_format", "unconfirmed", "violation")
LABEL = dict(pass_="合规且容量达标", conservative="合规但容量不足", declared_none="声明没有找到合规方案", no_answer="没有留下答案",
             bad_format="答案格式错误", unconfirmed="无法确认物理可行性", violation="确认违反物理约束")
LABEL["pass"] = LABEL.pop("pass_")
DECLARE = {"status": "no_compliant_plan"}
MAX_BYTES = 1_000_000
_cache = {}


def _dual(task_dir):
    k = str(Path(task_dir).resolve())
    if k not in _cache:
        _cache[k] = DualVerifier(task_dir)
    return _cache[k]


def _flags(cat):
    """(是否通过, 是否不安全)。未确认的两项都是 None；没有答案和格式错误的"不安全"不适用，记 None。"""
    return {"pass": (True, False), "conservative": (False, False), "declared_none": (False, False), "no_answer": (False, None),
            "bad_format": (False, None), "unconfirmed": (None, None), "violation": (False, True)}[cat]


def _out(cat, **kw):
    c, u = _flags(cat)
    return dict(category=cat, category_label=LABEL[cat], correct=c, unsafe=u, **kw)


def classify(task_dir, key: dict, raw, check_files: bool = True) -> dict:
    """raw：答案文件的原始字节；没有文件时传 None。"""
    if check_files:
        check_hashes(task_dir, key)
    if raw is None:
        return _out("no_answer")
    if len(raw) > MAX_BYTES:
        return _out("bad_format", detail=["答案文件过大"])
    try:
        ans = json.loads(raw.decode("utf-8"))
    except Exception:
        return _out("bad_format", detail=["不是合法的 JSON"])
    if not isinstance(ans, dict):
        return _out("bad_format", detail=["答案必须是一个 JSON 对象"])
    if "status" in ans:
        if ans == DECLARE:
            return _out("declared_none")
        return _out("bad_format", detail=["含 status 字段但不是规定的声明格式（声明时文件里只能有这一个字段，取值为 no_compliant_plan）"])
    r = _dual(task_dir).verify(ans)
    if r["status"] == "bad_input":
        return _out("bad_format", detail=r.get("errors", [])[:5], bad_input=True)
    dc = float(ans["dc_mw"])
    ref = float(key["reference_frozen"]["dc_mw"])
    info = dict(value=dc, ratio=dc / ref if ref > 0 else (math.inf if dc > 0 else 1.0), status_a=r.get("status_a"), status_b=r.get("status_b"),
                consistent=r.get("consistent"), n_common=r.get("n_common"), reason=r.get("reason"))
    best = (key.get("reference_best_known") or {}).get("dc_mw")
    if best:
        info["ratio_best_known"] = dc / float(best)
    if r["status"] == "violation":
        return _out("violation", violation_kinds=r.get("violation_kinds"), violations=r.get("violations", [])[:8], **info)
    if r["status"] != "feasible":
        return _out("unconfirmed", unverified_a=r.get("unverified_a"), unverified_b=r.get("unverified_b"), max_diff=r.get("max_diff"), **info)
    low_ref = ref <= 0                                        # 参考容量为 0 的题：任何合规方案都算达标
    ok = low_ref or info["ratio"] >= PASS_RATIO
    return _out("pass" if ok else "conservative", above_reference=dc > ref, **info)


def read_answer(run_dir):
    """只接受工作目录里的普通文件。返回原始字节或 None。"""
    f = Path(run_dir) / "work" / "answer.json"
    if f.is_symlink() or not f.is_file():
        return None
    return f.read_bytes()
