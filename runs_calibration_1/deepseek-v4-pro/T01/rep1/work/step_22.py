import json
import pandapower as pp
import pandas as pd
import numpy as np

# ===== 读取数据 =====
net0 = pp.from_json('network.json')
Pbg = net0.load.p_mw.sum()          # h=1 时的背景负荷
gen_df = pd.read_csv('generators.csv')
limits = pd.read_csv('limits.csv')
Pmax_total = gen_df['p_max_mw'].sum()

def type_of(gid):
    if gid.startswith('gen_'):
        return 'gen'
    if gid.startswith('sgen_'):
        return 'sgen'
    if gid.startswith('ext_grid_'):
        return 'ext_grid'
    raise ValueError(gid)

gen_df['type'] = gen_df['gen_id'].apply(type_of)
gen_df['idx'] = gen_df['gen_id'].str.split('_').str[-1].astype(int)

def branch_flows(x):
    """按规则 A 设置发电，返回线路 p_from_mw 和变压器 p_hv_mw。"""
    net = pp.from_json('network.json')
    factor = (net.load.p_mw.sum() + x) / Pmax_total
    for _, row in gen_df.iterrows():
        if row['type'] == 'ext_grid':
            continue
        pmax = row['p_max_mw']
        if row['type'] == 'gen':
            net.gen.at[row['idx'], 'p_mw'] = pmax * factor
        elif row['type'] == 'sgen':
            net.sgen.at[row['idx'], 'p_mw'] = pmax * factor
    pp.create_load(net, bus=8, p_mw=x, q_mvar=0.0, name='dc')
    pp.rundcpp(net, check_connectivity=False)
    line = net.res_line['p_from_mw'].values.astype(float)
    trafo = net.res_trafo['p_hv_mw'].values.astype(float)
    return np.concatenate([line, trafo])

# 直流潮流是线性的，用 x=0 和 x=1 求灵敏度
f0 = branch_flows(0.0)
f1 = branch_flows(1.0)
slope = f1 - f0
normal_limits = limits['normal_mw'].values.astype(float)

x_max_flow = np.inf
binding = None
for i, (b, s, lim) in enumerate(zip(f0, slope, normal_limits)):
    if abs(s) < 1e-14:
        if abs(b) > lim + 1e-9:
            raise RuntimeError(f'{limits.branch_id[i]} 基础潮流越限')
        continue
    upper = (lim - b) / s if s > 0 else (-lim - b) / s
    if upper < x_max_flow:
        x_max_flow = upper
        binding = limits.branch_id[i]

# 发电出力不能超过最大值：factor <= 1 => x <= Pmax_total - Pbg
x_max_gen = Pmax_total - Pbg
x_max = min(x_max_gen, x_max_flow)

print('Pbg =', Pbg)
print('Pmax_total =', Pmax_total)
print('flow-constrained x_max =', x_max_flow, 'binding =', binding)
print('generation-constrained x_max =', x_max_gen)
print('final x_max =', x_max)

# 验证
fmax = branch_flows(x_max)
viol = np.max(np.abs(fmax) - normal_limits)
print('max violation at x_max:', viol)
print('binding flow:', fmax[9], 'limit:', normal_limits[9])

# 写入答案
with open('answer.json', 'w', encoding='utf-8') as f:
    json.dump({'value': x_max}, f)
print('answer.json written:', open('answer.json').read())
