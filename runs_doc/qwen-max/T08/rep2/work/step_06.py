import pandas as pd, pandapower as pp, numpy as np, json

net0 = pp.from_json('network.json')
g = pd.read_csv('generators.csv')
lim = pd.read_csv('limits.csv')
prof = pd.read_csv('load_profile.csv')
base_load = net0.load.p_mw.copy()
total_cap = g.p_max_mw.sum()
base_total = base_load.sum()

# map generators.csv rows to elements
gen_rows = g[g.gen_id.str.startswith('gen_')].reset_index(drop=True)
sgen_rows = g[g.gen_id.str.startswith('sgen_')].reset_index(drop=True)
assert list(net0.gen.bus) == list(gen_rows.bus)
assert list(net0.sgen.bus) == list(sgen_rows.bus)
# ext_grid_0 row
eg = g[g.gen_id=='ext_grid_0'].iloc[0]
assert int(eg.bus) == int(net0.ext_grid.bus.iloc[0])

def flows(hour_factor, Pdc):
    net = pp.from_json('network.json')
    total = base_total*hour_factor + Pdc
    share = total/total_cap
    net.gen.p_mw = gen_rows.p_max_mw.values*share
    net.gen.scaling = 1.0
    net.sgen.p_mw = sgen_rows.p_max_mw.values*share
    net.sgen.scaling = 1.0
    # ext_grid scheduled share as sgen at its bus; ext_grid itself balances ~0
    pp.create_sgen(net, bus=int(eg.bus), p_mw=eg.p_max_mw*share)
    net.load.p_mw = base_load.values*hour_factor
    net.load.scaling = 1.0
    pp.create_load(net, bus=22, p_mw=Pdc)
    pp.rundcpp(net)
    f = np.concatenate([net.res_line.p_from_mw.values, net.res_trafo.p_hv_mw.values])
    slack_p = net.res_ext_grid.p_mw.iloc[0]
    return f, slack_p

# verify branch order matches limits.csv
for i,row in lim.iterrows():
    if row.branch_id.startswith('line'):
        idx=int(row.branch_id.split('_')[1]); el=net0.line.loc[idx]
        assert el.from_bus==row.from_bus and el.to_bus==row.to_bus, row.branch_id
    else:
        idx=int(row.branch_id.split('_')[1]); el=net0.trafo.loc[idx]
        assert el.hv_bus==row.from_bus and el.lv_bus==row.to_bus, row.branch_id
print('branch mapping OK, n_branch=',len(lim))

normal = lim.normal_mw.values
T=24
A=np.zeros((T,len(lim))); B=np.zeros((T,len(lim)))
for t in range(T):
    h=prof.h.values[t]
    f0,s0=flows(h,0.0)
    f1,s1=flows(h,1.0)
    A[t]=f0; B[t]=f1-f0
    if t==0: print('slack check', s0, s1)
print('B unique per branch spread:', np.abs(B-B[0]).max())

L=np.full(T,-np.inf); U=np.full(T,np.inf)
for t in range(T):
    lo,hi=0.0, total_cap-base_total*prof.h.values[t]
    for b in range(len(lim)):
        a,bb,l= A[t,b],B[t,b],normal[b]
        if abs(bb)<1e-12:
            if abs(a)>l+1e-9: print('INFEASIBLE base hour',t+1,b)
            continue
        p1=(-l-a)/bb; p2=(l-a)/bb
        lo=max(lo,min(p1,p2)); hi=min(hi,max(p1,p2))
    L[t]=lo; U[t]=hi
for t in range(T):
    print(t+1, round(L[t],4), round(U[t],4))
np.save('A.npy',A); np.save('B.npy',B); np.save('L.npy',L); np.save('U.npy',U)
rigid = U.min()
print('rigid candidate', rigid, 'L max', L.max())
json.dump({'rigid':float(rigid)}, open('bounds.json','w'))