import pandapower as pp, pandas as pd, numpy as np, networkx as nx, json

net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv'); limits = pd.read_csv('limits.csv')
prof = pd.read_csv('load_profile.csv'); task=json.load(open('task.json'))
P=task['P']; T=task['hours']
sol = np.load('solution.npz'); d=sol['d']; r=sol['r']; phi=float(sol['phi'])
base_load = net.load.p_mw.values.copy(); S=base_load.sum(); tot=gens.p_max_mw.sum()
gen_map=[(g.rsplit('_',1)[0], int(g.rsplit('_',1)[1]), pm) for g,pm in zip(gens.gen_id,gens.p_max_mw)]
branches=[]
for _,row in limits.iterrows():
    tab,idx = row.branch_id.rsplit('_',1); branches.append((tab,int(idx),row.normal_mw,row.emergency_mw))
dc_idx = pp.create_load(net, bus=7, p_mw=0.0)

def flows(h,draw):
    net.load.loc[net.load.index!=dc_idx,'p_mw']=h*base_load
    net.load.at[dc_idx,'p_mw']=draw
    L=h*S+draw
    for tab,idx,pm in gen_map:
        if tab!='ext_grid':
            net[tab].at[idx,'p_mw']=pm*L/tot; net[tab].at[idx,'scaling']=1.0
    pp.rundcpp(net, check_connectivity=False)
    f=np.array([net.res_line.p_from_mw.at[i] if t=='line' else net.res_trafo.p_hv_mw.at[i] for t,i,_,_ in branches])
    return f

def connected():
    g=nx.Graph(); g.add_nodes_from(net.bus.index)
    for i in net.line.index[net.line.in_service]: g.add_edge(net.line.from_bus.at[i],net.line.to_bus.at[i])
    for i in net.trafo.index[net.trafo.in_service]: g.add_edge(net.trafo.hv_bus.at[i],net.trafo.lv_bus.at[i])
    return nx.is_connected(g)

worst_n=0; worst_e=0
for t in range(T):
    h=prof.h.values[t]; draw=P-d[t]+r[t]
    f=flows(h,draw)
    worst_n=max(worst_n, np.max(np.abs(f)/limits.normal_mw.values))
    for k,(tab,idx,nm,em) in enumerate(branches):
        net[tab].at[idx,'in_service']=False
        if connected():
            fc=flows(h,draw)
            mask=np.ones(len(branches),bool); mask[k]=False
            worst_e=max(worst_e, np.max(np.abs(fc[mask])/limits.emergency_mw.values[mask]))
        net[tab].at[idx,'in_service']=True
print('worst normal loading ratio:', worst_n)
print('worst emergency loading ratio:', worst_e)
print('phi:', phi)
# feasibility checks
C=np.cumsum(d); R=np.cumsum(r)
print('d<=phiP:', d.max()<=phi*P+1e-9, 'r<=0.15P:', r.max()<=0.15*P+1e-9)
print('R<=C:', (R<=C+1e-9).all(), 'C(t-6)<=R:', all(C[t-6]<=R[t]+1e-9 for t in range(6,T)))
print('R(T)==C(T):', abs(R[-1]-C[-1])<1e-9, 'draw>=0:', (P-d+r>=0).all())
json.dump({'value': round(phi,6)}, open('answer.json','w'))
print(open('answer.json').read())