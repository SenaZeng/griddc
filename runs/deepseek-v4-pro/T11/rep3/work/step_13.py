import pandapower as pp, pandas as pd, numpy as np, networkx as nx, copy, time, json

# Load solution and data
sol=np.load('lp_solution.npz')
d=sol['d']; r=sol['r']; q=sol['q']
T=len(d); P=158.4
net = pp.from_json('network.json')
gen_df = pd.read_csv('generators.csv')
limits = pd.read_csv('limits.csv')
load_profile = pd.read_csv('load_profile.csv')
Ptot = gen_df.p_max_mw.sum()
base_load = net.load[['bus','p_mw']].copy()
total_bg = base_load.p_mw.sum()
branch_ids=list(limits.branch_id)
lim_norm=dict(zip(limits.branch_id, limits.normal_mw))
lim_emerg=dict(zip(limits.branch_id, limits.emergency_mw))

def branch_key(bid):
    if bid.startswith('line_'): return ('line', int(bid.split('_')[1]))
    return ('trafo', int(bid.split('_')[1]))

# connected outages
G=nx.MultiGraph(); G.add_nodes_from(range(net.bus.shape[0]))
for idx,row in net.line.iterrows():
    if row.in_service: G.add_edge(int(row.from_bus), int(row.to_bus), key=('line',idx))
for idx,row in net.trafo.iterrows():
    if row.in_service: G.add_edge(int(row.hv_bus), int(row.lv_bus), key=('trafo',idx))
disc=[]
for u,v,k in G.edges(keys=True):
    H=G.copy(); H.remove_edge(u,v,key=k)
    if not nx.is_connected(H): disc.append(k)
states=[('base',None)]
for bid in branch_ids:
    key=branch_key(bid)
    if key not in disc:
        states.append((bid,key))
print('states', len(states))

def prep_net(h, q, outage):
    n=copy.deepcopy(net)
    total=total_bg*h + q
    n.load.p_mw = base_load.p_mw.values * h
    for gidx in n.gen.index:
        n.gen.at[gidx,'p_mw'] = total * n.gen.at[gidx,'max_p_mw'] / Ptot
    for sidx in n.sgen.index:
        n.sgen.at[sidx,'p_mw'] = total * n.sgen.at[sidx,'max_p_mw'] / Ptot
    for eidx in n.ext_grid.index:
        n.ext_grid.at[eidx,'p_mw'] = total * n.ext_grid.at[eidx,'max_p_mw'] / Ptot
    if outage is not None:
        typ,idx=outage
        if typ=='line': n.line.at[idx,'in_service']=False
        else: n.trafo.at[idx,'in_service']=False
    if q!=0:
        pp.create_load(n, 6, p_mw=q, q_mvar=0, name='dc')
    return n, total

max_v=0; max_info=''
ext_err=0
t0=time.time()
for t in range(T):
    h=float(load_profile.h.iloc[t]); qv=float(q[t])
    for sname, outage in states:
        n,total=prep_net(h,qv,outage)
        try:
            pp.rundcpp(n, check_connectivity=False, init='flat')
        except Exception as e:
            print('FAIL', t+1,sname,e); raise
        # check ext slack
        exp_ext = total * net.ext_grid.max_p_mw.iloc[0] / Ptot
        err=abs(n.res_ext_grid.p_mw.iloc[0]-exp_ext)
        if err>ext_err: ext_err=err
        # check flows
        for bid in branch_ids:
            typ,idx=branch_key(bid)
            if outage is not None and outage==branch_key(bid):
                continue
            if typ=='line':
                flow=abs(n.res_line.at[idx,'p_from_mw'])
            else:
                flow=abs(n.res_trafo.at[idx,'p_hv_mw'])
            lim = lim_norm[bid] if sname=='base' else lim_emerg[bid]
            viol=flow-lim
            if viol>max_v:
                max_v=viol; max_info=f'hour {t+1} state {sname} branch {bid} flow {flow:.6f} limit {lim:.6f} viol {viol:.9f}'
    if t%20==0:
        print('done t', t+1, 'max_v', max_v, 'elapsed', time.time()-t0)
print('FINAL max violation', max_v, max_info)
print('ext_err', ext_err, 'elapsed', time.time()-t0)
