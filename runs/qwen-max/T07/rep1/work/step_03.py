import pandas as pd, numpy as np, pandapower as pp, json

net = pp.from_json('network.json')
g = pd.read_csv('generators.csv')
lim = pd.read_csv('limits.csv')
hs = pd.read_csv('load_profile.csv')['h'].values

# map csv gens to net elements
Gtot = g['p_max_mw'].sum()
print('Gtot', Gtot)
L0 = net.load.p_mw.sum()
print('L0', L0)

# check bus mapping
for _,r in g.iterrows():
    kind, idx = r.gen_id.rsplit('_',1); idx=int(idx)
    if kind=='gen': assert net.gen.at[idx,'bus']==r.bus and net.gen.at[idx,'p_mw']<=r.p_max_mw+1e-9 or True
    if kind=='gen': assert net.gen.at[idx,'bus']==r.bus
    if kind=='sgen': assert net.sgen.at[idx,'bus']==r.bus
    if kind=='ext_grid': assert net.ext_grid.at[idx,'bus']==r.bus
print('mapping ok')
print(net.trafo[['hv_bus','lv_bus','tap_pos','tap_neutral','shift_degree','vk_percent','sn_mva']])

def set_dispatch(total):
    ratio = total/Gtot
    for _,r in g.iterrows():
        kind, idx = r.gen_id.rsplit('_',1); idx=int(idx)
        if kind=='gen': net.gen.at[idx,'p_mw']=r.p_max_mw*ratio
        elif kind=='sgen': net.sgen.at[idx,'p_mw']=r.p_max_mw*ratio
    # ext_grid is slack; balance gives it its share automatically

def flows():
    f=[]
    for _,r in lim.iterrows():
        kind, idx = r.branch_id.rsplit('_',1); idx=int(idx)
        if kind=='line':
            res=net.res_line.loc[idx]
            f.append(max(abs(res.p_from_mw),abs(res.p_to_mw)))
            f[-1]=res.p_from_mw  # signed
        else:
            res=net.res_trafo.loc[idx]
            f.append(res.p_hv_mw)
    return np.array(f)

# Case A: h=1, P=0
net.load.p_mw = pp.from_json('network.json').load.p_mw.values
set_dispatch(L0)
pp.rundcpp(net)
print('ext_grid p (should be %.4f):'%(197*L0/Gtot), net.res_ext_grid.p_mw.values)
fA = flows()

# Case B: h=0, P=1 (load 1 MW at bus 6)
net.load.p_mw = 0.0
pp.create_load(net, bus=6, p_mw=1.0)
dc_idx = net.load.index[-1]
set_dispatch(1.0)
pp.rundcpp(net)
print('ext_grid p (should be %.4f):'%(197/Gtot), net.res_ext_grid.p_mw.values)
fB = flows()

# verify superposition with random h,P full run
base_load = pp.from_json('network.json').load.p_mw.values
h_test, P_test = 0.73, 40.0
net.load.p_mw = base_load*h_test
net.load.at[dc_idx,'p_mw']=P_test
set_dispatch(L0*h_test+P_test)
pp.rundcpp(net)
f_full = flows()
err = np.max(np.abs(f_full-(h_test*fA+P_test*fB)))
print('superposition max err:', err)

np.save('fA.npy',fA); np.save('fB.npy',fB)
print(pd.DataFrame({'branch':lim.branch_id,'fA':fA,'fB':fB,'lim':lim.normal_mw}))