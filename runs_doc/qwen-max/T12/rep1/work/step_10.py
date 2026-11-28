import pandapower as pp, pandas as pd, numpy as np, networkx as nx, copy, time
orig = pp.from_json('network.json')
gens = pd.read_csv('generators.csv'); limits = pd.read_csv('limits.csv')
prof = pd.read_csv('load_profile.csv')['h'].values
sol=np.load('lp_solution.npz'); pv=sol['p']
total_cap=gens['p_max_mw'].sum()
load_bus=np.zeros(len(orig.bus))
for idx,row in orig.load.iterrows():
    if row.in_service: load_bus[int(row.bus)]+=row.p_mw
F0=load_bus.sum()
normal=limits.normal_mw.values; emerg=limits.emergency_mw.values

def connected(n):
    G=nx.Graph(); G.add_nodes_from(n.bus.index)
    for idx,row in n.line.iterrows():
        if row.in_service: G.add_edge(int(row.from_bus),int(row.to_bus))
    for idx,row in n.trafo.iterrows():
        if row.in_service: G.add_edge(int(row.hv_bus),int(row.lv_bus))
    return nx.is_connected(G)

outages=[]
for bid in limits.branch_id:
    k,i=bid.split('_'); outages.append((k,int(i)))

t0=time.time(); worst_base=0; worst_cont=0; viol=[]
for t in range(168):
    f=prof[t]; p=pv[t]; L=F0*f+p
    n=copy.deepcopy(orig)
    n.load['p_mw']=orig.load['p_mw']*f
    pp.create_load(n,bus=7,p_mw=p)
    for idx in n.gen.index:
        c=gens.loc[gens.gen_id==f'gen_{idx}','p_max_mw'].values[0]; n.gen.at[idx,'p_mw']=c/total_cap*L
    for idx in n.sgen.index:
        c=gens.loc[gens.gen_id==f'sgen_{idx}','p_max_mw'].values[0]; n.sgen.at[idx,'p_mw']=c/total_cap*L
    pp.rundcpp(n)
    fl=np.concatenate([n.res_line.p_from_mw.values,n.res_trafo.p_hv_mw.values])
    ratio=np.abs(fl)/normal; worst_base=max(worst_base,ratio.max())
    if ratio.max()>1+1e-6: viol.append(('base',t+1,ratio.max()))
    for k,i in outages:
        n2=copy.deepcopy(n); n2[k].at[i,'in_service']=False
        if not connected(n2): continue
        pp.rundcpp(n2)
        fl2=np.concatenate([n2.res_line.p_from_mw.values,n2.res_trafo.p_hv_mw.values])
        ratio2=np.abs(fl2)/emerg
        ratio2=np.nan_to_num(ratio2,nan=0.0)
        worst_cont=max(worst_cont,ratio2.max())
        if ratio2.max()>1+1e-6: viol.append((f'{k}_{i}',t+1,ratio2.max()))
print('time',time.time()-t0)
print('worst base loading ratio:',worst_base)
print('worst contingency ratio:',worst_cont)
print('violations:',viol[:10], 'count', len(viol))