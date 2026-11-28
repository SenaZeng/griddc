import pandapower as pp, pandas as pd, numpy as np, pickle, networkx as nx
g=pd.read_csv('generators.csv'); lim=pd.read_csv('limits.csv')
fund=pp.from_json('network.json'); nb=len(fund.bus)
Pload=fund.load.p_mw.sum(); Pmax=g.p_max_mw.sum()
pmax_bus=np.zeros(nb); load_bus=np.zeros(nb)
for _,r in g.iterrows(): pmax_bus[int(r.bus)]+=r.p_max_mw
for _,r in fund.load.iterrows(): load_bus[int(r.bus)]+=r.p_mw
p_a=pmax_bus/Pmax*Pload-load_bus; p_b=pmax_bus/Pmax; p_b[2]-=1
def make_net(slack_bus=0,out=None):
    m=pp.from_json('network.json')
    m.load['p_mw']=0.0; m.load['q_mvar']=0.0
    m.sgen['p_mw']=0.0; m.sgen['q_mvar']=0.0
    m.gen['in_service']=False; m.shunt['in_service']=False
    m.ext_grid['bus']=slack_bus
    if out is not None:
        if out.startswith('line_'): m.line.loc[int(out[5:]),'in_service']=False
        else: m.trafo.loc[int(out[6:]),'in_service']=False
    return m
def flows(D,out=None):
    inj=p_a+D*p_b
    m=make_net(0,out)
    for b in range(nb):
        if abs(inj[b])>1e-12: pp.create_sgen(m,b,p_mw=float(inj[b]),q_mvar=0.0)
    pp.rundcpp(m)
    f={}
    for i in m.line.index: f[f'line_{i}']=m.res_line.loc[i,'p_from_mw']
    for i in m.trafo.index: f[f'trafo_{i}']=m.res_trafo.loc[i,'p_hv_mw']
    return f
branches=[f'line_{i}' for i in fund.line.index]+[f'trafo_{i}' for i in fund.trafo.index]
norm=dict(zip(lim.branch_id,lim.normal_mw)); emer=dict(zip(lim.branch_id,lim.emergency_mw))
for D in [106.80738385817295, 107.3, 110.0]:
    worst=[]
    for out in [None]+branches:
        if out=='line_9': continue
        f=flows(D,out); L=norm if out is None else emer
        for br in branches:
            if br==out: continue
            worst.append((abs(f[br])/L[br],br,out,f[br],L[br]))
    worst.sort(reverse=True)
    print('D=',D, [ (round(w[0],6),w[1],w[2]) for w in worst[:4]])
