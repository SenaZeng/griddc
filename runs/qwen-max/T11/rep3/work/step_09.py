import pandapower as pp, pandas as pd, numpy as np, json, time, copy

net0 = pp.from_json('network.json')
limits = pd.read_csv('limits.csv'); gens = pd.read_csv('generators.csv')
h = pd.read_csv('load_profile.csv').h.values
ans = json.load(open('answer.json')); d=np.array(ans['d']); r=np.array(ans['r'])
P=158.4; T=168
x = P - d + r
N = limits.normal_mw.values; E = limits.emergency_mw.values
branches=[(b.split('_')[0], int(b.split('_')[1])) for b in limits.branch_id]
nl=len(branches)
dat=np.load('sens.npz'); conn=dat['conn']

base_load = net0.load.p_mw.copy()
load_b=np.zeros(len(net0.bus))
for _,row in net0.load.iterrows(): load_b[int(row.bus)]+=row.p_mw
tot_pmax = gens.p_max_mw.sum()
genmap={}
for _,row in gens.iterrows():
    gid=row.gen_id; typ,idx=gid.split('_'); idx=int(idx)
    genmap.setdefault(typ,{})[idx]=row.p_max_mw

def flows(net):
    f=np.zeros(nl)
    for j,(typ,idx) in enumerate(branches):
        f[j]= net.res_line.at[idx,'p_from_mw'] if typ=='line' else net.res_trafo.at[idx,'p_hv_mw']
    return f

t0=time.time()
worst_normal=0; worst_cont=0; worst_info=None
for t in range(T):
    net = copy.deepcopy(net0)
    S = h[t]*load_b.sum() + x[t]
    net.load.p_mw = h[t]*base_load
    # add DC load at bus 6
    net.load.loc[net.load.bus==6,'p_mw'] += x[t]
    for typ in ['gen','sgen']:
        tab = getattr(net,typ)
        for idx,pmax in genmap.get(typ,{}).items():
            tab.at[idx,'p_mw'] = pmax*S/tot_pmax
    pp.rundcpp(net)
    f=flows(net)
    ratio=np.abs(f)/N
    if ratio.max()>worst_normal: worst_normal=ratio.max()
    # sanity: ext_grid picks rule-A value
    if t==0:
        print('ext_grid p:', net.res_ext_grid.p_mw.values, 'expected', 197*S/tot_pmax)
    for j in range(nl):
        if not conn[j]: continue
        nc = copy.deepcopy(net)
        typ,idx=branches[j]
        if typ=='line': nc.line.at[idx,'in_service']=False
        else: nc.trafo.at[idx,'in_service']=False
        pp.rundcpp(nc)
        fc=flows(nc)
        mask=np.ones(nl,bool); mask[j]=False
        rc=np.abs(fc[mask])/E[mask]
        if rc.max()>worst_cont:
            worst_cont=rc.max(); worst_info=(t+1, limits.branch_id[j])
print('time', time.time()-t0)
print('worst normal ratio:', worst_normal)
print('worst contingency ratio:', worst_cont, worst_info)