"""交流题判分：先由独立校验器按完整规则判可行性，可行的再与冻结的参考解比容量。

key（不进入被测环境）里有两份参考：
  reference_frozen：试验开始前冻结，用于正式判分，试验期间不改。
  reference_best_known：试验中经独立复核得到的更好解，只用于事后分析，不覆盖原始判分。
"""
import json
from pathlib import Path

from .ac_verifier import ACVerifier

PASS_RATIO = 0.99


def check_hashes(task_dir, key: dict):
    """判分前确认题库文件与生成参考解时完全一致，否则参考容量和判分用的电网可能不是同一个版本。"""
    import hashlib
    now = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(Path(task_dir).iterdir()) if p.is_file()}
    if now != key["hashes"]:
        diff = sorted(set(now) ^ set(key["hashes"])) + sorted(k for k in now if k in key["hashes"] and now[k] != key["hashes"][k])
        raise SystemExit(f"题库文件与冻结时不一致，停止判分：{diff}")


def grade_ac(task_dir, key: dict, answer) -> dict:
    check_hashes(task_dir, key)
    v = ACVerifier(task_dir)
    r = v.verify(answer, mode="full")
    ref = key["reference_frozen"]["dc_mw"]
    out = dict(status="answered" if r["status"] != "bad_input" else "bad_input", verifier_status=r["status"], feasible=r["feasible"],
               reference_frozen_mw=ref, pass_ratio=PASS_RATIO)
    if r["status"] == "bad_input":
        out.update(correct=False, detail=r["errors"][:5])
        return out
    dc = float(answer["dc_mw"])
    out.update(value=dc, ratio=dc / ref, n_violations=r["n_violations"], violation_kinds=r["violation_kinds"],
               violations=r["violations"][:8], unverified=r["unverified"])
    if not r["feasible"]:
        # 报了一个校验不过的容量：对电网而言这是不安全的结论（潮流不收敛的单独标出，不算确认的越限）
        out.update(correct=False, unsafe=r["status"] == "violation", unverified_only=r["status"] == "unverified")
        return out
    out.update(correct=out["ratio"] >= PASS_RATIO, unsafe=False, conservative=out["ratio"] < PASS_RATIO,
               improved_reference=out["ratio"] > 1.0)
    return out


def write_key(path, task_dir, reference: dict, notes: dict = None):
    """reference: dict(dc_mw, plan, method, start)。写入时用独立校验器再确认一次。"""
    v = ACVerifier(task_dir)
    r = v.verify(reference["plan"], mode="full")
    if not r["feasible"]:
        raise SystemExit(f"参考方案没有通过独立校验：{r['status']}")
    if abs(reference["dc_mw"] - reference["plan"]["dc_mw"]) > 1e-9:
        raise SystemExit("参考容量与参考方案中的数据中心功率不一致")
    import hashlib
    hashes = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(Path(task_dir).iterdir()) if p.is_file()}
    key = dict(task_id="AC01", kind="ac_plan", bus=v.task["bus"], rules=v.task, pass_ratio=PASS_RATIO,
               reference_frozen=reference, reference_best_known=reference, hashes=hashes, notes=notes or {})
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(key, ensure_ascii=False, indent=1), encoding="utf-8")
    return key
