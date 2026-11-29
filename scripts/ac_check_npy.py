"""用原始数组（全精度）复核 deepseek-v4-pro 第 3 次运行保存的中间方案（文档 12 第 6A 节的补记）。

用法： python scripts/ac_check_npy.py bench_out_ac/tasks/AC01 runs_ac/deepseek-v4-pro/AC01/rep3/work
只读取数组，不执行模型写的程序。数组的顺序由保存它们的代码确定：9 台机组有功、9 台机组电压设定、平衡机电压设定、数据中心功率。
"""
import sys
from pathlib import Path

import numpy as np

from gdbench.ac_dual import DualVerifier

task, work = sys.argv[1], Path(sys.argv[2])
d = DualVerifier(task)
for name in ("base_opt.npy", "feas_450.npy", "ac_feas_350.npy"):
    a = np.load(work / name, allow_pickle=False).astype(float).ravel()
    if a.shape != (20,):
        print(name, "形状不是 20，跳过", a.shape)
        continue
    plan = dict(dc_mw=float(a[19]), p_mw={f"gen_{i}": float(a[i]) for i in range(9)},
                vm_pu={**{f"gen_{i}": float(a[9 + i]) for i in range(9)}, "ext_grid_0": float(a[18])})
    r = d.verify(plan)
    if r["status"] == "bad_input":
        print(name, plan["dc_mw"], "格式或范围不合法：", r["errors"][:3])
        continue
    ra = d.a.verify(plan, full_list=True)
    states = sorted({v["state"] for v in ra["violations"]})
    print(f"{name}: 功率 {plan['dc_mw']:.4f} MW，合并判定 {r['status']}；越限 {ra['n_violations']} 条，涉及 {len(states)} 个情形"
          f"（基态{'越限' if 'base' in states else '合规'}），不收敛 {ra['unverified']}；两套校验最大差 {r['max_diff']}")
