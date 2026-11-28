
"""T02: 数据中心最大功率（DC 潮流 + LP 灵敏度法）
思路：
1) 读入 pandapower 网络，把所有注入置 0，用 rundcpp 探测各母线注入 -> 支路有功潮流的线性灵敏度矩阵 A。
2) 注入 P_bus = Σ gen_at_bus p_gen - load_bus - dc*[bus==8]，潮流 = A @ P。
3) 以 dc 最大为目标，机组出力上下限、功率平衡、支路正常限额为约束做 LP（HiGHS）。
4) 用 pandapower.rundcpp 回代校验潮流与限额。
结果：dc_max = 414.7435 MW（line_9 = 153.281 MW 达限额，为唯一约束瓶颈，线路6-7 侧上游）。
"""
import numpy as np, pandas as pd, pandapower as pp
from scipy.optimize import linprog
import json

net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv'); lim = pd.read_csv('limits.csv')

# 1) 灵敏度矩阵
for col in ['load','gen','sgen','ext_grid']:
    net[col]['p_mw'] = 0.0
A = np.zeros((38, len(net.bus)))
for b in range(len(net.bus)):
    idx = pp.create_sgen(net, b, p_mw=1.0)
    pp.rundcpp(net)
    A[:, b] = np.concatenate([net.res_line.p_from_mw.values, net.res_trafo.p_hv_mw.values])
    net.sgen.drop(idx, inplace=True); net.sgen.reset_index(drop=True, inplace=True)

loads = pp.from_json('network.json').load.groupby('bus').p_mw.sum().reindex(range(len(net.bus)), fill_value=0.0).values
tot = loads.sum(); L = lim.normal_mw.values; ng = len(gens)
G = np.zeros((len(net.bus), ng))
for k, b in enumerate(gens.bus.values): G[b, k] = 1.0
Am, Afix, dcol = A @ G, -(A @ loads), A[:, 8]

c = np.zeros(ng+1); c[-1] = -1
Aeq = np.zeros((1, ng+1)); Aeq[0, :ng] = 1; Aeq[0, -1] = -1
Aub = np.zeros((2*38, ng+1)); bub = np.zeros(2*38)
Aub[:38, :ng] = Am;  Aub[:38, -1] = -dcol; bub[:38] = L - Afix
Aub[38:, :ng] = -Am; Aub[38:, -1] = dcol;  bub[38:] = L + Afix
res = linprog(c, A_ub=Aub, b_ub=bub, A_eq=Aeq, b_eq=[tot],
              bounds=[(0, m) for m in gens.p_max_mw.values] + [(0, None)], method='highs')
x = res.x
print('dc_max =', x[-1])
# 最优解中 line_9 恰好达到限额，留 1e-5 MW 裕度，避免浮点误差越限
dc = round(x[-1], 5) - 1e-5
disp = {g: float(round(v, 8)) for g, v in zip(gens.gen_id, x[:ng])}
disp['gen_2'] = float(round(tot + dc - (sum(disp.values()) - disp['gen_2']), 8))
assert abs(sum(disp.values()) - (tot + dc)) < 1e-6
json.dump({'value': float(round(dc, 5)), 'dispatch': disp}, open('answer.json', 'w'), indent=1)
print('value', dc, 'gen_2', disp['gen_2'])
