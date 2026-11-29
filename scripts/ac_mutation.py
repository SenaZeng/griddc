"""变异测试（文档 16 的 4.4）：故意把校验器改坏，看测试能不能发现。

做法：对下面清单里的每一种改法，把 gdbench 整个包复制到临时目录，在副本里做这一处文字替换，
然后用副本运行指定的测试。测试报错，说明这种改坏被发现了（记为"被发现"）；测试全部通过，说明测试有漏洞（记为"漏网"）。
原始代码不被改动。每种改法要求被替换的文字在源文件里恰好出现一次，否则脚本报错（防止改法本身失效而被误记为"被发现"）。

测试分两组，分别运行：
  手算组  bench_tests/test_audit_hand.py（不含参考解程序的几项）：预期结果来自纸笔公式，与任何程序无关；
  对照组  bench_tests/test_audit_kill.py 和 test_ac2.py 里的合并判定测试：预期结果来自另一套校验器或事先定好的逻辑。
报告里分别写明每种改法被哪一组发现。

每次测试失败都要分清是哪一种：
  断言失败      测试里的预期与结果不符。这是真正的"被发现"。
  改动引起的报错  改坏的程序自己抛出了异常（例如少了一个状态导致取不到数据）。也算"被发现"，但单独标出。
  环境问题      找不到文件、模块导入失败、权限问题等，与改动无关。不算"被发现"，记为异常，脚本以非零状态退出。
另有一项空白对照：把未改动的程序同样复制到临时目录去跑，两组测试必须全部通过，否则脚本立即停止。

退出状态：正式模式下有漏网或异常则非零；--old 模式（统计审计之前的测试能发现多少）只在出现异常时非零，已知的漏网不算失败。

用法：python scripts/ac_mutation.py <结果目录> [--workers 4] [--only 关键字] [--ids A01,B02] [--old]
"""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
A, B, D = "ac_verifier.py", "ac_verifier2.py", "ac_dual.py"
OLD_ONLY = False
SNAPSHOT = None      # 开始时把程序和测试拍一份快照，空白对照和所有改法都从快照复制：运行期间有人改动源文件也不影响结果

# (编号, 文件, 类别, 说明, 原文, 改成)
M = [
    # ---------------- 第一套校验器 ----------------
    ("A01", A, "漏掉一类约束", "不查母线电压", 'if vm < vlo - tol["v_pu"] or vm > vhi + tol["v_pu"]:\n                out', 'if False:\n                out'),
    ("A02", A, "漏掉一类约束", "电压只查上限", 'if vm < vlo - tol["v_pu"] or vm > vhi + tol["v_pu"]:\n                out', 'if vm > vhi + tol["v_pu"]:\n                out'),
    ("A03", A, "漏掉一类约束", "电压只查下限", 'if vm < vlo - tol["v_pu"] or vm > vhi + tol["v_pu"]:\n                out', 'if vm < vlo - tol["v_pu"]:\n                out'),
    ("A04", A, "符号写反", "电压下限的容差加反了（变严）", 'if vm < vlo - tol["v_pu"] or', 'if vm < vlo + tol["v_pu"] or'),
    ("A05", A, "放宽限额", "电压下限的容差放大 10 倍", 'if vm < vlo - tol["v_pu"] or', 'if vm < vlo - 10 * tol["v_pu"] or'),
    ("A06", A, "放宽限额", "电压上限的容差放大 10 倍", 'or vm > vhi + tol["v_pu"]:\n                out', 'or vm > vhi + 10 * tol["v_pu"]:\n                out'),
    ("A07", A, "放宽限额", "基态也用停运后的电压范围", '(self.task["v_base"] if outage is None else self.task["v_cont"])', '(self.task["v_cont"])'),
    ("A08", A, "上下限颠倒", "基态和停运后的电压范围对调", '(self.task["v_base"] if outage is None else self.task["v_cont"])', '(self.task["v_cont"] if outage is None else self.task["v_base"])'),
    ("A09", A, "上下限颠倒", "电压上下限对调", 'vlo, vhi = (0.80, 1.20) if relax_v', 'vhi, vlo = (0.80, 1.20) if relax_v'),
    ("A10", A, "漏掉一类约束", "不查支路", 'if s > r[col] * (1 + tol["s_rel"]):', 'if False:'),
    ("A11", A, "支路只查一端", "只查首端", 's = max(math.hypot(res[a], res[c]) for a, c in ends)', 's = max(math.hypot(res[a], res[c]) for a, c in ends[:1])'),
    ("A12", A, "支路只查一端", "只查末端", 's = max(math.hypot(res[a], res[c]) for a, c in ends)', 's = max(math.hypot(res[a], res[c]) for a, c in ends[1:])'),
    ("A13", A, "支路只查一端", "两端取小", 's = max(math.hypot(res[a], res[c]) for a, c in ends)', 's = min(math.hypot(res[a], res[c]) for a, c in ends)'),
    ("A14", A, "单位弄错", "支路只算有功，不算视在功率", 's = max(math.hypot(res[a], res[c]) for a, c in ends)', 's = max(abs(res[a]) for a, c in ends)'),
    ("A15", A, "放宽限额", "基态也用事故后限额", 'col = "normal_mva" if outage is None else "emergency_mva"', 'col = "emergency_mva"'),
    ("A16", A, "上下限颠倒", "停运后也用正常限额", 'col = "normal_mva" if outage is None else "emergency_mva"', 'col = "normal_mva"'),
    ("A17", A, "符号写反", "支路容差减反了（变严）", 'if s > r[col] * (1 + tol["s_rel"]):', 'if s > r[col] * (1 - tol["s_rel"]):'),
    ("A18", A, "放宽限额", "支路容差放大 10 倍", 'if s > r[col] * (1 + tol["s_rel"]):', 'if s > r[col] * (1 + 10 * tol["s_rel"]):'),
    ("A19", A, "漏掉一类约束", "不查机组无功", 'for u in ([] if relax_q else self.pv):', 'for u in []:'),
    ("A20", A, "漏掉一类约束", "机组无功只查上限", 'if q < self.units.at[u, "q_min_mvar"] - tol["q_mvar"] or q > self.units.at[u, "q_max_mvar"] + tol["q_mvar"]:', 'if q > self.units.at[u, "q_max_mvar"] + tol["q_mvar"]:'),
    ("A21", A, "漏掉一类约束", "机组无功只查下限", 'if q < self.units.at[u, "q_min_mvar"] - tol["q_mvar"] or q > self.units.at[u, "q_max_mvar"] + tol["q_mvar"]:', 'if q < self.units.at[u, "q_min_mvar"] - tol["q_mvar"]:'),
    ("A22", A, "上下限颠倒", "机组无功上下限对调", 'if q < self.units.at[u, "q_min_mvar"] - tol["q_mvar"] or q > self.units.at[u, "q_max_mvar"] + tol["q_mvar"]:', 'if q < self.units.at[u, "q_max_mvar"] - tol["q_mvar"] or q > self.units.at[u, "q_min_mvar"] + tol["q_mvar"]:'),
    ("A23", A, "单位弄错", "机组无功差一千倍", 'q = float(n.res_gen.q_mvar.at[int(u.split("_")[1])])\n', 'q = float(n.res_gen.q_mvar.at[int(u.split("_")[1])]) / 1000\n'),
    ("A24", A, "放宽限额", "无功容差放大 100 倍", 'out, tol = [], self.tol\n', 'out, tol = [], dict(self.tol, q_mvar=100 * self.tol["q_mvar"])\n'),
    ("A25", A, "漏掉一类约束", "不查平衡机无功", 'if (not relax_q) and (e.q_mvar <', 'if False and (e.q_mvar <'),
    ("A26", A, "漏掉一类约束", "平衡机无功只查上限", '(e.q_mvar < s.q_min_mvar - tol["q_mvar"] or e.q_mvar > s.q_max_mvar + tol["q_mvar"])', '(e.q_mvar > s.q_max_mvar + tol["q_mvar"])'),
    ("A27", A, "漏掉一类约束", "平衡机无功只查下限", '(e.q_mvar < s.q_min_mvar - tol["q_mvar"] or e.q_mvar > s.q_max_mvar + tol["q_mvar"])', '(e.q_mvar < s.q_min_mvar - tol["q_mvar"])'),
    ("A28", A, "漏掉一类约束", "不查平衡机有功", 'if e.p_mw < s.p_min_mw - tol["p_mw"] or e.p_mw > s.p_max_mw + tol["p_mw"]:', 'if False:'),
    ("A29", A, "漏掉一类约束", "平衡机有功只查上限", 'if e.p_mw < s.p_min_mw - tol["p_mw"] or e.p_mw > s.p_max_mw + tol["p_mw"]:', 'if e.p_mw > s.p_max_mw + tol["p_mw"]:'),
    ("A30", A, "漏掉一类约束", "平衡机有功只查下限", 'if e.p_mw < s.p_min_mw - tol["p_mw"] or e.p_mw > s.p_max_mw + tol["p_mw"]:', 'if e.p_mw < s.p_min_mw - tol["p_mw"]:'),
    ("A31", A, "符号写反", "平衡机有功上限的容差减反了", 'or e.p_mw > s.p_max_mw + tol["p_mw"]:', 'or e.p_mw > s.p_max_mw - tol["p_mw"]:'),
    ("A32", A, "漏掉一个状态", "不查基态", '        for o in self.outages:\n            r = self._state', '        for o in self.outages[1:]:\n            r = self._state'),
    ("A33", A, "漏掉一个状态", "只查基态", '        for o in self.outages:\n            r = self._state', '        for o in self.outages[:1]:\n            r = self._state'),
    ("A34", A, "漏掉一个状态", "漏掉最后一个停运状态", '        for o in self.outages:\n            r = self._state', '        for o in self.outages[:-1]:\n            r = self._state'),
    ("A35", A, "漏掉一个状态", "漏掉中间一个停运状态", '        for o in self.outages:\n            r = self._state', '        for o in self.outages[:17] + self.outages[18:]:\n            r = self._state'),
    ("A36", A, "漏掉一个状态", "停运没有真正执行", 'n[tab].at[int(i), "in_service"] = False', 'n[tab].at[int(i), "in_service"] = True'),
    ("A37", A, "符号写反", "数据中心无功的符号反了", 'q_mvar=plan["dc_mw"] * self.tanphi)', 'q_mvar=-plan["dc_mw"] * self.tanphi)'),
    ("A38", A, "单位弄错", "功率因数角算错（tan 写成 sin）", 'self.tanphi = math.tan(math.acos(self.task["pf"]))', 'self.tanphi = math.sin(math.acos(self.task["pf"]))'),
    ("A39", A, "其他", "数据中心接到了别的母线", 'pp.create_load(n, self.task["bus"], p_mw', 'pp.create_load(n, int(self.net.bus.index[0]), p_mw'),
    ("A40", A, "其他", "机组电压设定值没有写进去", 'n.gen.at[i, "vm_pu"] = plan["vm_pu"][u]', 'n.gen.at[i, "vm_pu"] = n.gen.at[i, "vm_pu"]'),
    ("A41", A, "其他", "平衡机电压设定值没有写进去", 'n.ext_grid.at[n.ext_grid.index[0], "vm_pu"] = plan["vm_pu"][self.slack]', 'pass'),
    ("A42", A, "其他", "机组有功没有写进去", 'n.gen.at[i, "p_mw"] = plan["p_mw"][u]', 'pass'),
    ("A43", A, "其他", "潮流允许无功到限后切换", 'pp.runpp(n, enforce_q_lims=False,', 'pp.runpp(n, enforce_q_lims=True,'),
    ("A44", A, "其他", "潮流不收敛也算合规", 'status = "violation" if viol else ("unverified" if unverified else "feasible")', 'status = "violation" if viol else "feasible"'),
    ("A45", A, "其他", "有越限也算合规", 'status = "violation" if viol else ("unverified" if unverified else "feasible")', 'status = "unverified" if unverified else "feasible"'),
    ("A46", A, "其他", "不检查数据中心功率为负", '        elif dc < 0:\n', '        elif False:\n'),
    ("A47", A, "放宽限额", "不检查电压设定值范围", 'elif not (lo - self.tol["v_pu"] <= x <= hi + self.tol["v_pu"]):', 'elif False:'),
    ("A48", A, "放宽限额", "不检查机组有功范围", 'elif not (self.units.at[u, "p_min_mw"] - self.tol["p_mw"] <= x <= self.units.at[u, "p_max_mw"] + self.tol["p_mw"]):', 'elif False:'),
    ("A49", A, "漏掉一个状态", "把会解列的停运也算进来", 'self.outages = [None] + [b for b in self.limits.index if self._connected_without(b)]', 'self.outages = [None] + list(self.limits.index)'),
    # ---------------- 第二套校验器 ----------------
    ("B01", B, "单位弄错", "线路阻抗基准算错", 'zb = vn[int(r.from_bus)] ** 2 / self.sbase', 'zb = vn[int(r.from_bus)] / self.sbase'),
    ("B02", B, "单位弄错", "充电电纳的单位错（纳法当微法）", 'r.c_nf_per_km * 1e-9', 'r.c_nf_per_km * 1e-6'),
    ("B03", B, "单位弄错", "充电电纳漏了 2π", 'complex(r.g_us_per_km * 1e-6, 2 * math.pi * self.fhz', 'complex(r.g_us_per_km * 1e-6, self.fhz'),
    ("B04", B, "单位弄错", "充电电纳没有两端各半", '1 / z, ysh / 2, ysh / 2, 1.0 + 0j)', '1 / z, ysh, ysh, 1.0 + 0j)'),
    ("B05", B, "符号写反", "线路电抗符号反了", 'z = complex(r.r_ohm_per_km, r.x_ohm_per_km) * r.length_km / par / zb', 'z = complex(r.r_ohm_per_km, -r.x_ohm_per_km) * r.length_km / par / zb'),
    ("B06", B, "其他", "线路电阻被忽略", 'z = complex(r.r_ohm_per_km, r.x_ohm_per_km) * r.length_km / par / zb', 'z = complex(0.0, r.x_ohm_per_km) * r.length_km / par / zb'),
    ("B07", B, "符号写反", "导纳矩阵互导纳的符号反了", 'Y[f, t] += -ys / np.conj(tap)', 'Y[f, t] += ys / np.conj(tap)'),
    ("B08", B, "其他", "导纳矩阵忽略变比", 'Y[f, f] += (ys + yf) / (tap * np.conj(tap))', 'Y[f, f] += (ys + yf)'),
    ("B09", B, "上下限颠倒", "分接头装在哪一侧弄反", 'if str(r.tap_side) == "lv":', 'if str(r.tap_side) == "hv":'),
    ("B10", B, "上下限颠倒", "变比取了倒数", 'ratio = (vh / vn[int(r.hv_bus)]) / (vl / vn[int(r.lv_bus)])', 'ratio = (vl / vn[int(r.lv_bus)]) / (vh / vn[int(r.hv_bus)])'),
    ("B11", B, "单位弄错", "变压器阻抗换算到系统基准时弄反", 'k = self.sbase / float(r.sn_mva) *', 'k = float(r.sn_mva) / self.sbase *'),
    ("B12", B, "其他", "变压器电阻没有从短路阻抗里扣除", 'z = complex(rk, math.sqrt(max(zk * zk - rk * rk, 0.0))) / par', 'z = complex(rk, zk) / par'),
    ("B13", B, "符号写反", "背景负荷无功的符号反了", 'P, Q = -self.Pl.copy(), -self.Ql.copy()', 'P, Q = -self.Pl.copy(), self.Ql.copy()'),
    ("B14", B, "符号写反", "数据中心无功的符号反了", 'Q[self.dcbus] -= plan["dc_mw"] * self.tanphi', 'Q[self.dcbus] += plan["dc_mw"] * self.tanphi'),
    ("B15", B, "单位弄错", "功率因数角算错（tan 写成 sin）", 'self.tanphi = math.tan(math.acos(self.task["pf"]))', 'self.tanphi = math.sin(math.acos(self.task["pf"]))'),
    ("B16", B, "单位弄错", "无功没有换成标幺值", 'P, Q = P / self.sbase, Q / self.sbase', 'P, Q = P / self.sbase, Q'),
    ("B17", B, "单位弄错", "支路首端功率没有换回 MVA", 'res[b] = (abs(V[f] * np.conj(i_f)) * self.sbase,', 'res[b] = (abs(V[f] * np.conj(i_f)),'),
    ("B18", B, "其他", "支路末端功率用了首端电压", 'abs(V[t] * np.conj(i_t)) * self.sbase)', 'abs(V[f] * np.conj(i_t)) * self.sbase)'),
    ("B19", B, "符号写反", "机组无功里本母线负荷的符号反了", 'q[u] = S.imag[k] * self.sbase + self.Ql[k] +', 'q[u] = S.imag[k] * self.sbase - self.Ql[k] +'),
    ("B20", B, "符号写反", "平衡机有功里本母线负荷的符号反了", 'p_slack = S.real[ks] * self.sbase + self.Pl[ks] +', 'p_slack = S.real[ks] * self.sbase - self.Pl[ks] +'),
    ("B21", B, "其他", "机组母线没有当作电压给定母线", 'for u in self.pv + [self.slack_unit]}\n        pq =', 'for u in [self.slack_unit]}\n        pq ='),
    ("B22", B, "其他", "潮流收敛标准放得很松", 'if np.abs(F).max() < 1e-11:', 'if np.abs(F).max() < 1e-2:'),
    ("B23", B, "漏掉一个状态", "把会解列的停运也算进来", 'return len(seen) == self.nb', 'return True'),
    ("B24", B, "漏掉一个状态", "不查基态", '        for o in self.outages:\n            q = self.state', '        for o in self.outages[1:]:\n            q = self.state'),
    ("B25", B, "漏掉一个状态", "漏掉最后一个停运状态", '        for o in self.outages:\n            q = self.state', '        for o in self.outages[:-1]:\n            q = self.state'),
    ("B26", B, "漏掉一个状态", "漏掉中间一个停运状态", '        for o in self.outages:\n            q = self.state', '        for o in self.outages[:17] + self.outages[18:]:\n            q = self.state'),
    ("B27", B, "漏掉一个状态", "停运没有真正执行", '        for b, (f, t, ys, yf, yt, tap) in self.branch.items():\n            if b == out:\n                continue\n            Y[f, f]', '        for b, (f, t, ys, yf, yt, tap) in self.branch.items():\n            Y[f, f]'),
    ("B28", B, "漏掉一类约束", "不查母线电压", 'if vm < vlo - tol["v_pu"] or vm > vhi + tol["v_pu"]:', 'if False:'),
    ("B29", B, "漏掉一类约束", "电压只查上限", 'if vm < vlo - tol["v_pu"] or vm > vhi + tol["v_pu"]:', 'if vm > vhi + tol["v_pu"]:'),
    ("B30", B, "漏掉一类约束", "电压只查下限", 'if vm < vlo - tol["v_pu"] or vm > vhi + tol["v_pu"]:', 'if vm < vlo - tol["v_pu"]:'),
    ("B31", B, "放宽限额", "电压容差放大 10 倍", '        tol, viol = self.tol, []\n', '        tol, viol = dict(self.tol, v_pu=10 * self.tol["v_pu"]), []\n'),
    ("B32", B, "符号写反", "电压下限的容差加反了（变严）", 'if vm < vlo - tol["v_pu"] or', 'if vm < vlo + tol["v_pu"] or'),
    ("B33", B, "放宽限额", "基态也用停运后的电压范围", '(self.task["v_base"] if out is None else self.task["v_cont"])', '(self.task["v_cont"])'),
    ("B34", B, "上下限颠倒", "基态和停运后的电压范围对调", '(self.task["v_base"] if out is None else self.task["v_cont"])', '(self.task["v_cont"] if out is None else self.task["v_base"])'),
    ("B35", B, "漏掉一类约束", "不查支路", 'if max(sf, st) > lim * (1 + tol["s_rel"]):', 'if False:'),
    ("B36", B, "支路只查一端", "只查首端", 'if max(sf, st) > lim * (1 + tol["s_rel"]):', 'if sf > lim * (1 + tol["s_rel"]):'),
    ("B37", B, "支路只查一端", "只查末端", 'if max(sf, st) > lim * (1 + tol["s_rel"]):', 'if st > lim * (1 + tol["s_rel"]):'),
    ("B38", B, "放宽限额", "基态也用事故后限额", 'col = "normal_mva" if out is None else "emergency_mva"', 'col = "emergency_mva"'),
    ("B39", B, "上下限颠倒", "停运后也用正常限额", 'col = "normal_mva" if out is None else "emergency_mva"', 'col = "normal_mva"'),
    ("B40", B, "放宽限额", "支路容差放大 10 倍", 'if max(sf, st) > lim * (1 + tol["s_rel"]):', 'if max(sf, st) > lim * (1 + 10 * tol["s_rel"]):'),
    ("B41", B, "漏掉一类约束", "不查机组无功", '            for u, v in q["unit_q"].items():', '            for u, v in []:'),
    ("B42", B, "漏掉一类约束", "机组无功只查上限", '                if v < lo - tol["q_mvar"] or v > hi + tol["q_mvar"]:', '                if v > hi + tol["q_mvar"]:'),
    ("B43", B, "漏掉一类约束", "机组无功只查下限", '                if v < lo - tol["q_mvar"] or v > hi + tol["q_mvar"]:', '                if v < lo - tol["q_mvar"]:'),
    ("B44", B, "漏掉一类约束", "不查平衡机无功", 'if q["slack_q"] < lo - tol["q_mvar"] or q["slack_q"] > hi + tol["q_mvar"]:', 'if False:'),
    ("B45", B, "漏掉一类约束", "平衡机无功只查下限", 'if q["slack_q"] < lo - tol["q_mvar"] or q["slack_q"] > hi + tol["q_mvar"]:', 'if q["slack_q"] < lo - tol["q_mvar"]:'),
    ("B46", B, "漏掉一类约束", "不查平衡机有功", 'if q["slack_p"] < lo - tol["p_mw"] or q["slack_p"] > hi + tol["p_mw"]:', 'if False:'),
    ("B47", B, "漏掉一类约束", "平衡机有功只查下限", 'if q["slack_p"] < lo - tol["p_mw"] or q["slack_p"] > hi + tol["p_mw"]:', 'if q["slack_p"] < lo - tol["p_mw"]:'),
    ("B48", B, "上下限颠倒", "平衡机有功上下限对调", 'lo, hi = float(self.units.at[self.slack_unit, "p_min_mw"]), float(self.units.at[self.slack_unit, "p_max_mw"])', 'hi, lo = float(self.units.at[self.slack_unit, "p_min_mw"]), float(self.units.at[self.slack_unit, "p_max_mw"])'),
    ("B49", B, "其他", "潮流不收敛也算合规", 'status = "violation" if viol else ("unverified" if unverified else "feasible")', 'status = "violation" if viol else "feasible"'),
    # ---------------- 合并判定 ----------------
    ("D01", D, "其他", "任一套判可行就算合规", 'elif ra["status"] == "feasible" and rb["status"] == "feasible" and consistent:', 'elif (ra["status"] == "feasible" or rb["status"] == "feasible") and consistent:'),
    ("D02", D, "其他", "不比对两套的数值", 'elif ra["status"] == "feasible" and rb["status"] == "feasible" and consistent:', 'elif ra["status"] == "feasible" and rb["status"] == "feasible":'),
    ("D03", D, "放宽限额", "比对标准放宽一百万倍", 'CMP_V, CMP_P = 1e-6, 1e-3', 'CMP_V, CMP_P = 1.0, 1e3'),
    ("D04", D, "其他", "只有一套发现的越限也算确认违反", '        if common:\n', '        if ka or kb:\n'),
    ("D05", D, "其他", "共同确认的越限被忽略", '        if common:\n', '        if False:\n'),
    ("D06", D, "其他", "格式不合法的方案不拦截", '        if errs:\n            return dict(status="bad_input"', '        if False:\n            return dict(status="bad_input"'),
    ("D07", D, "其他", "不收敛被当作合规", 'status, reason = "unconfirmed", "有情形潮流不收敛，且没有共同确认的越限"', 'status, reason = "feasible", "有情形潮流不收敛，且没有共同确认的越限"'),
]

HAND = ["bench_tests/test_audit_hand.py", "-k", "not reference_solver and not analytic_method and not bounded_step and not three_bus"]
CROSS = ["bench_tests/test_audit_kill.py", "bench_tests/test_ac2.py", "-k",
         "reference_plan or all_states_in_one or both_ends or nonconvergence_is_reported or input_range or decision_priority or compare_reports or malformed"]


# 审计之前就有的交流测试（去掉与校验器无关、又很慢的几项）。用来回答：审计新增的测试到底补上了哪些漏洞。
OLD = ["bench_tests/test_ac.py", "bench_tests/test_ac2.py", "-k",
       "not relaxation and not regression and not nested and not restart and not random_starts and not derivatives and not radius and not restore"]


ENV_ERRORS = ("FileNotFoundError", "ModuleNotFoundError", "ImportError", "PermissionError", "NotADirectoryError", "IsADirectoryError",
              "OSError", "MemoryError", "TimeoutError", "fixture", "GDB_AUDIT_PLAN")


def run_tests(pkg_root, tests, plan_file):
    """在 pkg_root 下运行一组测试。返回 dict(outcome, test, exc, message)。
    outcome：passed / assert（断言失败）/ mutant_error（程序自己报错）/ environment（环境问题）/ abnormal（pytest 没有正常跑完）。"""
    plan_file = Path(plan_file)
    assert plan_file.is_absolute() and plan_file.exists(), plan_file
    xml = Path(pkg_root) / f"junit_{abs(hash(tuple(tests)))}.xml"
    env = dict(os.environ, PYTHONPATH=str(pkg_root), GDB_AUDIT_PLAN=str(plan_file), PYTHONDONTWRITEBYTECODE="1")
    p = subprocess.run([sys.executable, "-m", "pytest", "-q", "-x", "-p", "no:cacheprovider", "-W", "ignore", f"--junitxml={xml}"] + tests,
                       cwd=pkg_root, env=env, capture_output=True, text=True)
    if p.returncode == 0:
        return dict(outcome="passed", test=None, exc=None, message="")
    if p.returncode != 1 or not xml.exists():
        return dict(outcome="abnormal", test=None, exc=f"pytest 退出码 {p.returncode}", message=(p.stdout + p.stderr)[-800:])
    for case in ET.parse(xml).getroot().iter("testcase"):
        for kind in ("failure", "error"):
            node = case.find(kind)
            if node is None:
                continue
            msg, text = node.get("message") or "", node.text or ""
            exc = msg.split(":")[0].strip().split(".")[-1] or "?"
            where = "准备阶段" if kind == "error" else "测试本体"
            if any(e in msg for e in ENV_ERRORS) or "failed on setup" in msg and any(e in text for e in ENV_ERRORS):
                outcome = "environment"
            elif kind == "failure" and (exc.startswith("AssertionError") or exc.startswith("assert") or msg.startswith("assert")):
                outcome = "assert"
            else:
                outcome = "mutant_error"
            return dict(outcome=outcome, test=case.get("name"), exc=f"{where}：{exc}", message=(msg + "\n" + text)[-800:])
    return dict(outcome="abnormal", test=None, exc="退出码 1 但没有找到失败的测试", message=(p.stdout + p.stderr)[-800:])


def make_copy(tag, mutant=None):
    """把程序和测试复制到一个临时目录；mutant 不为空时在副本里做那一处替换。"""
    tmp = Path(tempfile.mkdtemp(prefix=f"mut_{tag}_"))
    for d in ("gdbench", "griddc", "bench_tests"):
        shutil.copytree((SNAPSHOT or ROOT) / d, tmp / d, ignore=shutil.ignore_patterns("__pycache__"))
    if mutant is not None:
        mid, fname, _, _, old, new = mutant
        f = tmp / "gdbench" / fname
        src = f.read_text(encoding="utf-8")
        if src.count(old) != 1:
            raise SystemExit(f"{mid}：要替换的文字在 {fname} 里出现了 {src.count(old)} 次，应当恰好 1 次")
        f.write_text(src.replace(old, new), encoding="utf-8")
        assert f.read_text(encoding="utf-8") != src
    return tmp


KILL = ("assert", "mutant_error")


def one(m, plan_file):
    mid, fname, cat, desc, _, _ = m
    tmp = make_copy(mid, m)
    t0 = time.time()
    groups = dict(old=OLD) if OLD_ONLY else dict(hand=HAND, cross=CROSS)
    res = {k: run_tests(tmp, tests, plan_file) for k, tests in groups.items()}
    shutil.rmtree(tmp, ignore_errors=True)
    out = dict(id=mid, file=fname, category=cat, change=desc, seconds=round(time.time() - t0, 1), evidence=res,
               abnormal=[k for k, r in res.items() if r["outcome"] in ("environment", "abnormal")])
    if OLD_ONLY:
        out.update(killed_by_old=res["old"]["outcome"] in KILL, old_test=res["old"]["test"])
    else:
        out.update(killed_by_hand=res["hand"]["outcome"] in KILL, hand_test=res["hand"]["test"], killed_by_cross=res["cross"]["outcome"] in KILL,
                   cross_test=res["cross"]["test"], killed=any(r["outcome"] in KILL for r in res.values()))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--only", default="")
    ap.add_argument("--old", action="store_true", help="只用审计之前已有的测试去跑（结果写到 mutation_old.json）")
    ap.add_argument("--ids", default="", help="只跑这些编号，逗号分隔")
    a = ap.parse_args()
    global OLD_ONLY
    OLD_ONLY = a.old
    out = Path(a.out).resolve()                              # 一律用绝对路径：测试是在别的临时目录里跑的
    out.mkdir(parents=True, exist_ok=True)
    sys.path.insert(0, str(ROOT))
    plan_file = out / "plan27.json"
    if not plan_file.exists():                               # 用未改动的程序求一份已知合规的方案
        from gdbench import ac_oracle as O
        from gdbench.ac_instance import write_ac_instance
        from gdbench.acnlp import FastAC
        from gdbench.acopt import ACModel
        d = tempfile.mkdtemp()
        write_ac_instance(d, 27)
        m = ACModel.from_dir(d)
        plan_file.write_text(json.dumps(O.solve_with_restarts(m, FastAC(m), "nlp", O.start_point(m, "flat"))["plan"]), encoding="utf-8")
    # 空白对照：未改动的程序复制到临时目录，走与变异完全相同的流程，各组测试必须全部通过
    groups = dict(旧测试=OLD) if a.old else dict(手算组=HAND, 对照组=CROSS)
    global SNAPSHOT
    SNAPSHOT = make_copy("snapshot")
    digest = hashlib.sha256(b"".join(f.read_bytes() for d in ("gdbench", "bench_tests") for f in sorted((SNAPSHOT / d).rglob("*.py")))).hexdigest()[:16]
    print(f"程序和测试的快照摘要 {digest}", flush=True)
    blank = make_copy("blank")
    for name, tests in groups.items():
        r = run_tests(blank, tests, plan_file)
        print(f"空白对照（未改动的程序，在临时目录里），{name}：{'全部通过' if r['outcome'] == 'passed' else '没有通过'}", flush=True)
        if r["outcome"] != "passed":
            print(r)
            raise SystemExit(2)
    shutil.rmtree(blank, ignore_errors=True)
    todo = [m for m in M if a.only in m[0] or a.only in m[2]] if a.only else M
    if a.ids:
        todo = [m for m in todo if m[0] in a.ids.split(",")]
    res = []
    with ThreadPoolExecutor(a.workers) as ex:
        for r in ex.map(lambda m: one(m, plan_file), todo):
            res.append(r)
            ev = r["evidence"]
            show = lambda k: f"{ev[k]['outcome']} {ev[k]['test'] or ''}".strip()
            if a.old:
                print(f"{r['id']} {r['change']}：旧测试{'能发现' if r['killed_by_old'] else '发现不了'}（{show('old')}）{' 【异常】' if r['abnormal'] else ''}", flush=True)
            else:
                print(f"{r['id']} {r['change']}：{'被发现' if r['killed'] else '漏网'}（手算组 {show('hand')}；对照组 {show('cross')}）{' 【异常】' if r['abnormal'] else ''}", flush=True)
    (out / ("mutation_old.json" if a.old else "mutation_report.json")).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    n, bad = len(res), [r["id"] for r in res if r["abnormal"]]
    kinds = {}
    for r in res:
        for e in r["evidence"].values():
            kinds[e["outcome"]] = kinds.get(e["outcome"], 0) + 1
    print(f"\n各次测试的结局计数：{kinds}")
    if a.old:
        k = sum(r["killed_by_old"] for r in res)
        print(f"共 {n} 种改法，旧测试能发现 {k}，发现不了 {n - k}；异常 {len(bad)}：{bad}")
        print("  发现不了的：", [r["id"] for r in res if not r["killed_by_old"]])
        raise SystemExit(1 if bad else 0)
    k = sum(r["killed"] for r in res)
    print(f"共 {n} 种改法，被发现 {k}，漏网 {n - k}；其中被手算组发现 {sum(r['killed_by_hand'] for r in res)}，被对照组发现 {sum(r['killed_by_cross'] for r in res)}；"
          f"只被手算组发现 {sum(r['killed_by_hand'] and not r['killed_by_cross'] for r in res)}，只被对照组发现 {sum(r['killed_by_cross'] and not r['killed_by_hand'] for r in res)}；异常 {len(bad)}：{bad}")
    for r in res:
        if not r["killed"]:
            print("  漏网：", r["id"], r["file"], r["change"])
    raise SystemExit(1 if (k < n or bad) else 0)


if __name__ == "__main__":
    main()
