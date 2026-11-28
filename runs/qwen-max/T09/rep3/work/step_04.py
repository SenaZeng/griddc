import numpy as np, pandas as pd, pandapower as pp, json

net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
lim = pd.read_csv('limits.csv')
prof = pd.read_csv('load_profile.csv')
h = prof.sort_values('hour')['h'].to_numpy()
T = len(h); assert T==168

nb = len(net.bus)
load_base = np.zeros(nb)
for _,r in net.load.iterrows():
    load_base[int(r.bus)] += r.p_mw
Ltot = load_base.sum()
cap_bus = np.zeros(nb)
for _,r in gens.iterrows():
    cap_bus[int(r.bus)] += r.p_max_mw
share = cap_bus / cap_bus.sum()
print('total cap', cap_bus.sum(), 'Ltot', Ltot)

v_load = load_base - share*Ltot          # net consumption at h=1, dc=0
v_dc = -share.copy(); v_dc[0] += 1.0     # net consumption per MW of dc
print('sums', v_load.sum(), v_dc.sum())

# zero existing injections
net.load['p_mw'] = 0.0; net.load['q_mvar']=0.0
net.gen['p_mw'] = 0.0
net.sgen['p_mw'] = 0.0; net.sgen['q_mvar']=0.0

branch_ids = list(lim.branch_id)
def flows(v):
    for b in range(nb):
        pp.create_load(net, bus=b, p_mw=v[b], q_mvar=0.0)
    pp.rundcpp(net)
    f = []
    for bid in branch_ids:
        kind, idx = bid.split('_'); idx=int(idx)
        if kind=='line':
            f.append(net.res_line.at[idx,'p_from_mw'])
        else:
            f.append(net.res_trafo.at[idx,'p_hv_mw'])
    # remove created loads
    net.load = net.load.iloc[:len(net.load)-nb]
    return np.array(f)

a = flows(v_load)
b = flows(v_dc)
L = lim.normal_mw.to_numpy()

# verification with a full scenario
Ptest, htest = 100.0, 0.9
x = Ptest
net.load['p_mw']=0.0
for _,r in net.load.iterrows():
    pass
# rebuild loads: original loads scaled
orig = pp.from_json('network.json')
net.load['p_mw'] = orig.load.p_mw.to_numpy()*htest
# dc at bus0
dcidx = pp.create_load(net, bus=0, p_mw=x)
tot = Ltot*htest + x
for i,r in orig.gen.iterrows():
    gname=f'gen_{i}'
    pmax = gens.loc[gens.gen_id==gname,'p_max_mw'].iloc[0]
    net.gen.at[i,'p_mw'] = pmax*tot/cap_bus.sum()
for i,r in orig.sgen.iterrows():
    gname=f'sgen_{i}'
    pmax = gens.loc[gens.gen_id==gname,'p_max_mw'].iloc[0]
    net.sgen.at[i,'p_mw'] = pmax*tot/cap_bus.sum()
pp.rundcpp(net)
fcheck=[]
for bid in branch_ids:
    kind, idx = bid.split('_'); idx=int(idx)
    fcheck.append(net.res_line.at[idx,'p_from_mw'] if kind=='line' else net.res_trafo.at[idx,'p_hv_mw'])
fcheck=np.array(fcheck)
pred = a*htest + b*x
print('max verify err', np.abs(fcheck-pred).max())
print('ext_grid p', net.res_ext_grid.p_mw.iloc[0], 'expected', 197*tot/cap_bus.sum())

np.savez('coef.npz', a=a, b=b, L=L, h=h)
print('a range', a.min(), a.max(), 'b range', b.min(), b.max())