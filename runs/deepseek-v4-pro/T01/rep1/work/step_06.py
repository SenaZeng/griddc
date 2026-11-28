import pandapower as pp, pandas as pd, numpy as np, warnings, json
warnings.filterwarnings('ignore')
net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
limits = pd.read_csv('limits.csv')
Pmax_total = gens['p_max_mw'].sum()
load_total = net.load.p_mw.sum()
cap = Pmax_total - load_total

def set_and_get_signed(pdc):
    D = load_total + pdc
    k = D/Pmax_total
    for _, row in gens.iterrows():
        gid=row['gen_id']; p=row['p_max_mw']*k
        if gid.startswith('gen_'):
            net.gen.at[int(gid.split('_')[1]), 'p_mw'] = p
        elif gid.startswith('sgen_'):
            net.sgen.at[int(gid.split('_')[1]), 'p_mw'] = p
    pp.rundcpp(net, init='flat')
    signed = {}
    for idx in net.line.index:
        signed[f'line_{idx}'] = net.res_line.at[idx,'p_from_mw']
    for idx in net.trafo.index:
        signed[f'trafo_{idx}'] = net.res_trafo.at[idx,'p_hv_mw']
    return signed

s0 = set_and_get_signed(0)
s1 = set_and_get_signed(1)
# Compute delta b numerically
p_low = 0.0
p_high = cap
viol_details=[]
for name, lim in limits.set_index('branch_id')['normal_mw'].items():
    a = s0[name]
    b = (s1[name]-s0[name])/1.0
    # constraints -lim <= a + b p <= lim
    if abs(b) < 1e-12:
        if abs(a) > lim + 1e-9:
            print('infeasible', name, a, lim)
        continue
    cands = [(-lim - a)/b, (lim - a)/b]
    lo = min(cands); hi = max(cands)
    if lo > p_low: p_low = lo
    if hi < p_high: p_high = hi
    if abs(a) > lim and b>0:
        pass
print('interval', p_low, p_high)
# Identify binding constraints at upper
p_star = p_high
# verify
signed = set_and_get_signed(p_star)
viol = []
for name, lim in limits.set_index('branch_id')['normal_mw'].items():
    f = abs(signed[name])
    if f > lim+1e-7:
        viol.append((name, f, lim, f-lim))
print('p_star', p_star)
print('num viol', len(viol))
print('violations', viol[:20])
# binding
bind = [(name, abs(signed[name]), lim, abs(signed[name])/lim) for name, lim in limits.set_index('branch_id')['normal_mw'].items() if abs(abs(signed[name])-lim)<0.5]
print('near binding', bind)
# check at p_high+0.001
s_plus = set_and_get_signed(p_high+0.001)
violp=[]
for name, lim in limits.set_index('branch_id')['normal_mw'].items():
    f=abs(s_plus[name])
    if f>lim+1e-7: violp.append((name,f,lim,f-lim))
print('viol plus', violp)
