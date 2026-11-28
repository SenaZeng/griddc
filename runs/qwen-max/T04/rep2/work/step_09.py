code = '''
import pandapower as pp, numpy as np, pandas as pd, json
net0 = pp.from_json('network.json')
gens = pd.read_csv('generators.csv'); limits = pd.read_csv('limits.csv')
ans = json.load(open('answer.json'))
Pdc = ans['value']; disp = ans['dispatch']

def setup():
    net = pp.from_json('network.json')
    for _, r in gens.iterrows():
        gid = r.gen_id; p = disp[gid]
        if gid.startswith('gen_'):
            net.gen.at[int(gid.split('_')[1]), 'p_mw'] = p
        elif gid.startswith('sgen_'):
            net.sgen.at[int(gid.split('_')[1]), 'p_mw'] = p
        # ext_grid stays as slack; its output checked after solve
    pp.create_load(net, bus=1, p_mw=Pdc, q_mvar=0.0)
    return net

def flows(net):
    f = {}
    for _, r in limits.iterrows():
        bid = r.branch_id; kind, k = bid.split('_'); k = int(k)
        if kind == 'line':
            f[bid] = net.res_line.at[k, 'p_from_mw'] if net.line.at[k,'in_service'] else 0.0
        else:
            f[bid] = net.res_trafo.at[k, 'p_hv_mw'] if net.trafo.at[k,'in_service'] else 0.0
    return f

worst = -1e9; worst_id = None
net = setup(); pp.rundcpp(net)
print('ext_grid p =', net.res_ext_grid.p_mw.iloc[0], '(should be', disp['ext_grid_0'], ')')
f = flows(net)
for _, r in limits.iterrows():
    v = abs(f[r.branch_id]) - r.normal_mw
    if v > worst: worst, worst_id = v, ('base', r.branch_id)
print('base worst margin (MW over limit):', worst, worst_id)

for _, cr in limits.iterrows():
    bid = cr.branch_id; kind, k = bid.split('_'); k = int(k)
    net = setup()
    if kind == 'line': net.line.at[k,'in_service'] = False
    else: net.trafo.at[k,'in_service'] = False
    try:
        pp.rundcpp(net)
    except Exception as e:
        print(bid, 'solve failed (islanding?)', type(e).__name__); continue
    eg = net.res_ext_grid.p_mw.iloc[0]
    f = flows(net)
    w = -1e9; wid=None
    for _, r in limits.iterrows():
        if r.branch_id == bid: continue
        if kind=='line' and r.branch_id.startswith('line') and not net.line.at[int(r.branch_id.split('_')[1]),'in_service']: continue
        v = abs(f[r.branch_id]) - r.emergency_mw
        if v > w: w, wid = v, r.branch_id
    print(f'outage {bid}: ext_grid={eg:.4f}, worst over emergency = {w:.6f} at {wid}')
    if w > worst: worst, worst_id = w, (bid, wid)
print('GLOBAL worst violation:', worst, worst_id)
'''
open('verify.py','w').write(code)
exec(code)