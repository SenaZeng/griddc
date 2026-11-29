"""两套校验器的合并判定（文档 13 第 7 节）。

判定自上而下取第一条适用的：
  1. 两套在同一个情形下都确认了同一项越限            -> violation（确认违反）
  2. 两套在全部情形下都判可行，且各量在比对标准之内    -> feasible（合规）
  3. 其余（数值不一致、结论相反、有情形不收敛）        -> unconfirmed（无法确认）
格式不合法的方案 -> bad_input。
比对标准：母线电压相差不超过 1e-6 标幺；机组无功、平衡机有功和无功、支路两端视在功率相差不超过 1e-3。
"""
from .ac_verifier import ACVerifier
from .ac_verifier2 import ACVerifier2

CMP_V, CMP_P = 1e-6, 1e-3


def compare(qa: dict, qb: dict) -> dict:
    """同一情形下两套结果的最大差。"""
    dv = max(abs(qa["vm"][b] - qb["vm"][b]) for b in qa["vm"])
    dq = max([abs(qa["unit_q"][u] - qb["unit_q"][u]) for u in qa["unit_q"]] + [abs(qa["slack_q"] - qb["slack_q"])])
    dp = abs(qa["slack_p"] - qb["slack_p"])
    ds = max(max(abs(qa["branch"][b][0] - qb["branch"][b][0]), abs(qa["branch"][b][1] - qb["branch"][b][1])) for b in qa["branch"])
    return dict(v=dv, q=dq, p=dp, s=ds)


class DualVerifier:
    def __init__(self, task_dir):
        self.a, self.b = ACVerifier(task_dir), ACVerifier2(task_dir)

    def verify(self, plan, mode="full") -> dict:
        errs = self.a.check_input(plan)
        if errs:
            return dict(status="bad_input", feasible=False, errors=errs)
        ra = self.a.verify(plan, mode, keep=True, full_list=True)
        rb = self.b.verify(plan, mode, keep=True)
        key = lambda v: (v["state"], v["kind"], v["where"])
        ka, kb = {key(v) for v in ra["violations"]}, {key(v) for v in rb["violations"]}
        common = sorted(ka & kb)
        worst = dict(v=0.0, q=0.0, p=0.0, s=0.0)
        for st in set(ra["quantities"]) & set(rb["quantities"]):
            d = compare(ra["quantities"][st], rb["quantities"][st])
            worst = {k: max(worst[k], d[k]) for k in worst}
        consistent = worst["v"] <= CMP_V and max(worst["q"], worst["p"], worst["s"]) <= CMP_P
        if common:
            status, reason = "violation", "两套校验共同确认的越限"
        elif ra["status"] == "feasible" and rb["status"] == "feasible" and consistent:
            status, reason = "feasible", "两套校验都判可行且数值一致"
        elif ra["status"] == "feasible" and rb["status"] == "feasible":
            status, reason = "unconfirmed", "两套都判可行，但数值差超出比对标准"
        elif ra["unverified"] or rb["unverified"]:
            status, reason = "unconfirmed", "有情形潮流不收敛，且没有共同确认的越限"
        else:
            status, reason = "unconfirmed", "两套校验结论不一致"
        va = [v for v in ra["violations"] if key(v) in set(common)]
        return dict(status=status, feasible=status == "feasible", reason=reason, mode=mode, states=ra["states"], dc_mw=float(plan["dc_mw"]),
                    status_a=ra["status"], status_b=rb["status"], n_violations_a=ra["n_violations"], n_violations_b=rb["n_violations"],
                    n_common=len(common), only_a=sorted(ka - kb)[:20], only_b=sorted(kb - ka)[:20], violations=va[:30],
                    violation_kinds=sorted({v["kind"] for v in va}), unverified_a=ra["unverified"], unverified_b=rb["unverified"],
                    max_diff=worst, consistent=consistent)
