import pandapower as pp, pandas as pd, numpy as np, networkx as nx, json, pickle

g = pd.read_csv('generators.csv'); lim = pd.read_csv('limits.csv')
fund = pp.from_json('network.json'); nb=len(fund.bus)
Pload=fund.load.p_mw.sum(); Pmax=g.p_max_mw.sum()
pmax_bus=np.zeros(nb); load_bus=np.zeros(nb)
for _,r in g.iterrows(): pmax_bus[int(r.bus)]+=r.p_max_mw
for _,r in fund.load.iterrows(): load_bus[int(r.bus)]+=r.p_mw
p_a = pmax_bus/Pmax*Pload - load_bus
p_b = pmax_bus/Pmax

def make_net(slack_bus=0, out=None):
    m = pp.from_json('network.json')
    m.load['p_mw']=0.0; m.load['q_mvar']=0.0
    m.sgen['p_mw']=0.0; m.sgen['q_mvar']=0.0
    m.gen['in_service']=False; m.shunt['in_service']=False
    m.ext_grid['bus']=slack_bus
    if out is not None:
        if out.startswith('line_'): m.line.loc[int(out[5:]),'in_service']=False
        else: m.trafo.loc[int(out[6:]),'in_service']=False
    return m

def flows(inj,out=None,slack_bus=0):
    m=make_net(slack_bus,out)
    for b in range(nb):
        if abs(inj[b])>1e-12: pp.create_sgen(m,b,p_mw=float(inj[b]),q_mvar=0.0)
    pp.rundcpp(m)
    f={}
    for i in m.line.index: f[f'line_{i}']=m.res_line.loc[i,'p_from_mw']
    for i in m.trafo.index: f[f'trafo_{i}']=m.res_trafo.loc[i,'p_hv_mw']
    return f

def connected(out):
    G=nx.Graph(); G.add_nodes_from(range(nb))
    for i in fund.line.index:
        bid=f'line_{i}'
        if bid==out: continue
        G.add_edge(int(fund.line.loc[i,'from_bus']),int(fund.line.loc[i,'to_bus']))
    for i in fund.trafo.index:
        bid=f'trafo_{i}'
        if bid==out: continue
        G.add_edge(int(fund.trafo.loc[i,'hv_bus']),int(fund.trafo.loc[i,'lv_bus']))
    return nx.is_connected(G)

branches=[f'line_{i}' for i in fund.line.index]+[f'trafo_{i}' for i in fund.trafo.index]
norm=dict(zip(lim.branch_id,lim.normal_mw)); emer=dict(zip(lim.branch_id,lim.emergency_mw))
assert set(branches)==set(norm)

cases=[(None,None)]  # (monitored case outage, monitored branch handled inside)
data={}
Dmax=float('inf')
for out in [None]+branches:
    if out is not None and not connected(out):
        print('skip disconnected outage',out); continue
    f1=flows(p_a,out); f2=flows(p_a+p_b,out)
    L = norm if out is None else emer
    for br in branches:
        if br==out: continue
        a=f1[br]; b=f2[br]-f1[br]; l=L[br]
        data[(br,out)]=(a,b,l)
        if b>1e-12: Dmax=min(Dmax,(l-a)/b)
        elif b<-1e-12: Dmax=min(Dmax,(-l-a)/b)
        else:
            if abs(a)>l+1e-9: print('infeasible at D=0',br,out,a,l)
print('network Dmax', Dmax, 'gen headroom', Pmax-Pload)
pickle.dump((data,Dmax),open('data.pkl','wb'))
