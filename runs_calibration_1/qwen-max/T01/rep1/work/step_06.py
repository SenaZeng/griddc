code = '''
import pandapower as pp
import numpy as np, pandas as pd, json

def build_net(pdc):
    net = pp.from_json('network.json')
    gens = pd.read_csv('generators.csv')
    h = float(pd.read_csv('load_profile.csv').iloc[0]['h'])
    L = net.load.p_mw.sum()*h
    net.load['p_mw'] = net.load.p_mw*h
    net.load['q_mvar'] = 0.0
    # clear original dispatch
    net.gen = net.gen.iloc[0:0].copy()
    net.sgen = net.sgen.iloc[0:0].copy()
    if 'poly_cost' in net: net.poly_cost = net.poly_cost.iloc[0:0].copy()
    summax = gens.p_max_mw.sum()
    total = L + pdc
    for _,g in gens.iterrows():
        p = g.p_max_mw*total/summax
        if g.gen_id.startswith('ext_grid'):
            # ext_grid stays as slack; balanced system forces its injection to p
            net.ext_grid.loc[net.ext_grid.bus==g.bus, 'p_mw'] = p
        else:
            pp.create_sgen(net, bus=int(g.bus), p_mw=p, q_mvar=0.0)
    dc_idx = pp.create_load(net, bus=8, p_mw=pdc, q_mvar=0.0)
    return net, L, summax

def flows(pdc):
    net,L,summax = build_net(pdc)
    pp.rundcpp(net)
    f = {}
    for i in net.line.index:
        f[f'line_{i}'] = net.res_line.at[i,'p_from_mw']
    for i in net.trafo.index:
        f[f'trafo_{i}'] = net.res_trafo.at[i,'p_hv_mw']
    slack_p = net.res_ext_grid.p_mw.sum()
    return f, slack_p

limits = pd.read_csv('limits.csv').set_index('branch_id')
f0, s0 = flows(0.0)
f1, s1 = flows(1.0)
slope = {k: f1[k]-f0[k] for k in f0}

# check slack injection matches proportional share at pdc=0
gens = pd.read_csv('generators.csv')
L = f0  # placeholder
net,Ltot,summax = build_net(0.0)
ext_share = gens[gens.gen_id.str.startswith('ext_grid')].p_max_mw.sum()*Ltot/summax
print('slack at pdc=0:', s0, 'expected share:', ext_share)

lo, hi = 0.0, summax - Ltot   # generation cap constraint
rows=[]
for bid,row in limits.iterrows():
    a, b = f0[bid], slope[bid]
    lim = row.normal_mw
    # -lim <= a + b*P <= lim
    if abs(b) < 1e-12:
        if abs(a) > lim + 1e-9:
            print('INFEASIBLE at P=0:', bid, a, lim)
            hi = -1
        continue
    t1 = (-lim - a)/b
    t2 = ( lim - a)/b
    blo, bhi = min(t1,t2), max(t1,t2)
    lo = max(lo, blo); hi = min(hi, bhi)
    rows.append((bid, a, b, blo, bhi, lim))
df = pd.DataFrame(rows, columns=['branch','f0','slope','lo','hi','limit']).sort_values('hi')
print(df.head(10).to_string())
print('feasible interval:', lo, hi)
Pmax = hi
print('Pdc_max =', Pmax)

# verify with rundcpp at Pmax
fv, sv = flows(Pmax)
net,Ltot,summax = build_net(Pmax)
ext_share = gens[gens.gen_id.str.startswith('ext_grid')].p_max_mw.sum()*(Ltot+Pmax)/summax
print('slack at Pmax:', sv, 'expected:', ext_share)
viol = []
for bid,row in limits.iterrows():
    if abs(fv[bid]) > row.normal_mw + 1e-6:
        viol.append((bid, fv[bid], row.normal_mw))
print('violations:', viol)
binding = [(bid, fv[bid], limits.at[bid,'normal_mw']) for bid in limits.index if abs(abs(fv[bid])-limits.at[bid,'normal_mw'])<1e-4]
print('binding:', binding)
# check slightly above infeasible
fa,_ = flows(Pmax+0.01)
print('any violation at +0.01:', any(abs(fa[b])>limits.at[b,'normal_mw']+1e-9 for b in limits.index))

json.dump({'value': round(Pmax,4)}, open('answer.json','w'))
print(open('answer.json').read())
'''
open('solve.py','w').write(code)
exec(code)