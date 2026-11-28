import numpy as np, pandas as pd, pandapower as pp, time

net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv'); lim = pd.read_csv('limits.csv')
prof = pd.read_csv('load_profile.csv').sort_values('hour')
factors = prof['h'].to_numpy()
sch = np.load('schedule.npz'); p = sch['p']; f = sch['f']
P=157.3; total_cap = gens.p_max_mw.sum(); L0 = net.load.p_mw.sum()
cap_gen={}; cap_sgen={}
for _,r in gens.iterrows():
    k,i = r.gen_id.rsplit('_',1); i=int(i)
    if k=='gen': cap_gen[i]=r.p_max_mw
    elif k=='sgen': cap_sgen[i]=r.p_max_mw
dc = pp.create_load(net, bus=7, p_mw=0.0)
branches=[]
for _,r in lim.iterrows():
    k,i = r.branch_id.rsplit('_',1); branches.append((k,int(i),r.normal_mw,r.emergency_mw))

def check_hour(t):
    fac = factors[t]; L = fac*L0 + p[t]
    for i in net.load.index:
        if i!=dc: net.load.at[i,'scaling']=fac
    net.load.at[dc,'p_mw']=p[t]
    for i,c in cap_gen.items(): net.gen.at[i,'p_mw']=c/total_cap*L
    for i,c in cap_sgen.items(): net.sgen.at[i,'p_mw']=c/total_cap*L
    worst = -1e9; worst_desc=None
    # base
    pp.rundcpp(net)
    eg = net.res_ext_grid.p_mw.sum()
    assert abs(eg - 197/total_cap*L) < 1e-6, (t, eg, 197/total_cap*L)
    for k,i,n,e in branches:
        fl = net.res_line.at[i,'p_from_mw'] if k=='line' else net.res_trafo.at[i,'p_hv_mw']
        m = abs(fl)-n
        if m>worst: worst=m; worst_desc=('base',k,i,fl,n)
    # contingencies
    for k0,i0,_,_ in branches:
        if (k0,i0)==('line',9): continue
        if k0=='line': net.line.at[i0,'in_service']=False
        else: net.trafo.at[i0,'in_service']=False
        pp.rundcpp(net)
        for k,i,n,e in branches:
            if (k,i)==(k0,i0): continue
            fl = net.res_line.at[i,'p_from_mw'] if k=='line' else net.res_trafo.at[i,'p_hv_mw']
            m = abs(fl)-e
            if m>worst: worst=m; worst_desc=(f'{k0}_{i0}',k,i,fl,e)
        if k0=='line': net.line.at[i0,'in_service']=True
        else: net.trafo.at[i0,'in_service']=True
    return worst, worst_desc

t0=time.time()
worst_all=-1e9; wd=None; wt=None
for t in range(168):
    w,desc = check_hour(t)
    if w>worst_all: worst_all=w; wd=desc; wt=t
print('time', time.time()-t0)
print('worst margin (MW over limit):', worst_all, 'at hour', wt+1, wd)
print('f =', f)