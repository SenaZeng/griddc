"""新交流题组的出题（文档 13 第 3、4 节；执行定义见文档 24）：题目文件、保留题的负荷扰动和种子、参考解 key、冻结时的哈希。

不改动 ac_instance.py（AC01 的出题程序）：公开题的物理数据由它原样生成，这里只改题号；保留题在此基础上改写负荷。
不调用任何模型。
"""
import hashlib
import json
import shutil
from pathlib import Path

import numpy as np
import pandapower as pp

from .ac_dual import DualVerifier
from .ac_grade import PASS_RATIO
from .ac_instance import write_ac_instance
from .prompts_ac import render_ac2

KINDS = ("anchor", "type", "type", "type", "level", "level", "control", "lowcap")       # 文档 13 第 3 节题目表从上到下 8 行
SPREAD, MAX_TRIES = 0.10, 20
MODEL_FILES = ("prompt.md", "network.json", "generators_ac.csv", "limits_ac.csv")     # 给被测模型的文件；task_ac.json 不给，其中的数值题面里都有


def public_id(n: int) -> str:
    return f"AC1{n}"


def holdout_id(n: int) -> str:
    return f"AC5{n}"


# ---------- 保留题：负荷扰动和种子 ----------
def derive_seed(master: str, task_id: str, k: int) -> int:
    """由不公开的主种子按固定顺序派生第 k 个候选种子（k 从 0 起）。"""
    return int(hashlib.sha256(f"{master}|{task_id}|{k}".encode()).hexdigest()[:16], 16)


def load_factors(seed: int, p: np.ndarray) -> np.ndarray:
    """每个负荷乘以 (1 + e)，e 在 ±10% 内均匀取值；再整体乘一个系数，使总有功不变。有功和无功用同一个系数，功率因数不变。"""
    e = np.random.default_rng(seed).uniform(-SPREAD, SPREAD, len(p))
    f = 1.0 + e
    return f * (p.sum() / (p * f).sum())


def make_instance(out, task_id: str, bus: int, level: float, seed: int = None) -> dict:
    """生成一道题的数据文件。seed 为 None 是公开题；给了 seed 就是保留题，按该种子扰动负荷。返回题目信息和负荷的总量。"""
    out = Path(out)
    if out.exists():
        shutil.rmtree(out)
    task = write_ac_instance(out, bus, dict(load_level=level))
    net = pp.from_json(str(out / "network.json"))
    info = dict(nominal_p_mw=float(net.load.p_mw.sum()), nominal_q_mvar=float(net.load.q_mvar.sum()))
    if seed is not None:
        f = load_factors(seed, net.load.p_mw.values.astype(float))
        net.load["p_mw"] = net.load.p_mw.values * f
        net.load["q_mvar"] = net.load.q_mvar.values * f
        pp.to_json(net, str(out / "network.json"))
        info.update(factor_min=float(f.min()), factor_max=float(f.max()))
    info.update(total_p_mw=float(net.load.p_mw.sum()), total_q_mvar=float(net.load.q_mvar.sum()))
    task["task_id"] = task_id
    (out / "task_ac.json").write_text(json.dumps(task, ensure_ascii=False, indent=1), encoding="utf-8")
    return dict(task=task, **info)


def holdout_verdict(kind: str, public_cls, holdout: dict, background_ok: bool, classify) -> tuple:
    """一个候选种子是否通过（文档 13 第 4 节）。holdout 是该实例的五项容量汇总（bus.json 的内容）。返回 (是否通过, 原因)。"""
    if not background_ok:
        return False, "背景电网在 0 MW 时没有找到合规方案"
    if not holdout["candidate"]:
        return False, "参考解验收未通过，或参考容量不为正"
    c = holdout["problems"]["C"]["dc_mw"]
    if kind == "lowcap":
        return (True, "") if 0 < c <= 50 else (False, "不再满足低参考容量题的门槛")
    if kind != "control" and public_cls is None:
        return True, "配对的公开题没有物理类别（不参加分类），只要求背景合规和参考解验收"
    if not holdout["classifiable"]:
        return False, "对照问题验收未通过或不满足嵌套关系，无法确定物理类别"
    cls = classify(holdout["GV"], holdout["GQ"], holdout["GB"])
    if kind == "control":
        ok = cls == "low" and holdout["GB"] <= 0.05 and holdout["A_dc_n1"] > 0
        return (True, "") if ok else (False, "不再满足对照题的门槛")
    return (True, "") if cls == public_cls else (False, "物理类别与配对的公开题不同")


# ---------- 题目目录、隔离副本、key ----------
def write_prompt(task_dir, load_note: str):
    task = json.loads((Path(task_dir) / "task_ac.json").read_text(encoding="utf-8"))
    (Path(task_dir) / "prompt.md").write_text(render_ac2(task, task["task_id"], load_note), encoding="utf-8")


def write_sandbox(task_dir, sandbox_dir, forbidden=()):
    """给被测模型的隔离副本。forbidden 里的字符串（例如参考容量的写法）出现在题面里就停止。"""
    sb = Path(sandbox_dir)
    if sb.exists():
        shutil.rmtree(sb)
    sb.mkdir(parents=True)
    for name in MODEL_FILES:
        shutil.copy(Path(task_dir) / name, sb)
    text = (sb / "prompt.md").read_text(encoding="utf-8")
    for s in tuple(forbidden) + ("reference",):
        if s in text:
            raise SystemExit(f"题面里出现了不应出现的内容：{s}")
    return sb


def file_hashes(task_dir) -> dict:
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(Path(task_dir).iterdir()) if p.is_file()}


def write_key(path, task_dir, reference: dict, category: str, public: bool, physical_class=None, best_known=None, band=None, notes=None) -> dict:
    """新题组的 key。参考方案须经两套校验器合并判定为合规才写入。冻结参考容量与并列报告用的两项（最佳已知可行容量、容差带）分开存放。"""
    dual = DualVerifier(task_dir)
    r = dual.verify(reference["plan"])
    if r["status"] != "feasible":
        raise SystemExit(f"参考方案没有通过两套校验器的合并判定：{r['status']}（{r.get('reason')}）")
    if abs(reference["dc_mw"] - reference["plan"]["dc_mw"]) > 1e-9:
        raise SystemExit("参考容量与参考方案中的数据中心功率不一致")
    if not (np.isfinite(reference["dc_mw"]) and reference["dc_mw"] > 0):
        raise SystemExit("参考容量必须是有限正数")
    task = dual.a.task
    key = dict(task_id=task["task_id"], kind="ac_plan", protocol=2, bus=task["bus"], rules=task, pass_ratio=PASS_RATIO,
               category=category, public=bool(public), physical_class=physical_class,
               reference_frozen=reference,                                   # 判分只用这一项，冻结后不改
               reference_best_known=best_known or reference,                 # 并列报告用；日后被更好的方案刷新时记来源，不动上一项
               band=band, hashes=file_hashes(task_dir), dual_check=dict(status=r["status"], max_diff=r.get("max_diff")), notes=notes or {})
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(key, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    return key


# ---------- 最佳已知可行解：统一在这里刷新 ----------
def update_best_known(key: dict, dc_mw: float, plan: dict, source: str, method: str = "supplement", trace: dict = None) -> bool:
    """并列报告用的"最佳已知可行解"只能由更高的方案刷新，并记下每一次刷新的来源。口径固定为：满足名义约束，且经两套校验器合并判定为合规
    （调用的一方负责先确认这两点）。冻结参考容量（reference_frozen）和题目文件的哈希永远不在这里改动。返回是否刷新了。"""
    try:                                                                  # 两个容量都必须是有限数；缺失或 NaN 时下面的比较恒为假，会被放过（评审指出）
        mine, theirs = float(dc_mw), float(plan["dc_mw"])
    except (KeyError, TypeError, ValueError):
        raise SystemExit("登记的容量或方案里的数据中心功率缺失或不是数，拒绝写入")
    if not (np.isfinite(mine) and np.isfinite(theirs)):
        raise SystemExit("登记的容量或方案里的数据中心功率不是有限数，拒绝写入")
    if abs(theirs - mine) > 1e-9:
        raise SystemExit(f"登记的容量 {dc_mw} 与方案里的数据中心功率 {plan.get('dc_mw')} 不一致，拒绝写入")
    cur = float((key.get("reference_best_known") or key["reference_frozen"])["dc_mw"])
    cur = max(cur, float(key["reference_frozen"]["dc_mw"]))
    if not (np.isfinite(dc_mw) and dc_mw > cur + 1e-9):
        return False
    key["reference_best_known"] = dict(dc_mw=float(dc_mw), plan=plan, method=method, start=source)
    # trace：这个方案出自哪里，例如程序的提交号、结果文件的名字和哈希，日后可以追到原始记录
    key.setdefault("best_known_history", []).append(dict(dc_mw=float(dc_mw), source=source, method=method, replaced_mw=cur, trace=trace or {}))
    return True


# ---------- 冻结时提交到仓库的内容 ----------
def commitment(public_hashes: dict, holdout_list: list, salt: str) -> dict:
    """公开题：各文件的哈希。保留题：清单加上一个不公开的随机串之后的哈希（日后出示清单和随机串即可证明保留题在试验前已经确定）。
    holdout_list 的每一项是 dict(task_id, files=各文件哈希, reference_sha256)。返回的内容可以公开，不含保留题的任何数据。"""
    canon = json.dumps(sorted(holdout_list, key=lambda x: x["task_id"]), sort_keys=True, ensure_ascii=False)
    return dict(public=public_hashes, holdout_commitment=hashlib.sha256((salt + "|" + canon).encode()).hexdigest(), n_holdout=len(holdout_list))
