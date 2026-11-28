"""生成交流试验题 AC01 的数据文件。

算例：IEEE 39 节点（pandapower 的 case39）。设备参数不动；全部背景负荷的有功和无功同时乘以负荷水平系数。
支路正常限额取原始 rateA（视在功率，MVA）；事故后限额 = 正常限额 × emerg_factor，这是本试验的规定，不是原始数据。
"""
import json
from pathlib import Path

import numpy as np
import pandapower as pp
import pandapower.networks as pn

RULES = dict(load_level=0.90, pf=0.95, emerg_factor=1.2, v_base=[0.95, 1.05], v_cont=[0.90, 1.10], v_set=[0.95, 1.05],
             tol=dict(v_pu=1e-4, p_mw=0.05, q_mvar=0.05, s_rel=5e-4))


def write_ac_instance(out, bus: int, rules: dict = None) -> dict:
    r = dict(RULES, **(rules or {}))
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    net = pn.case39()
    net.load["p_mw"] *= r["load_level"]
    net.load["q_mvar"] *= r["load_level"]
    pp.to_json(net, str(out / "network.json"))
    vn = net.bus.vn_kv
    rows = ["branch_id,from_bus,to_bus,normal_mva,emergency_mva"]
    for i in net.line.index:
        s = float(np.sqrt(3) * vn.at[net.line.from_bus.at[i]] * net.line.max_i_ka.at[i])
        rows.append(f"line_{i},{net.line.from_bus.at[i]},{net.line.to_bus.at[i]},{s:.3f},{s * r['emerg_factor']:.3f}")
    for i in net.trafo.index:
        s = float(net.trafo.sn_mva.at[i])
        rows.append(f"trafo_{i},{net.trafo.hv_bus.at[i]},{net.trafo.lv_bus.at[i]},{s:.3f},{s * r['emerg_factor']:.3f}")
    (out / "limits_ac.csv").write_text("\n".join(rows) + "\n", encoding="utf-8")
    rows = ["unit_id,bus,matpower_bus,role,p_min_mw,p_max_mw,q_min_mvar,q_max_mvar"]
    for i in net.gen.index:
        g = net.gen.loc[i]
        rows.append(f"gen_{i},{int(g.bus)},{int(g.bus) + 1},voltage_controlled,0,{g.max_p_mw:g},{g.min_q_mvar:g},{g.max_q_mvar:g}")
    e = net.ext_grid.iloc[0]
    rows.append(f"ext_grid_0,{int(e.bus)},{int(e.bus) + 1},balancing,0,{e.max_p_mw:g},{e.min_q_mvar:g},{e.max_q_mvar:g}")
    (out / "generators_ac.csv").write_text("\n".join(rows) + "\n", encoding="utf-8")
    task = dict(task_id="AC01", bus=int(bus), **r)
    (out / "task_ac.json").write_text(json.dumps(task, ensure_ascii=False, indent=1), encoding="utf-8")
    return task
