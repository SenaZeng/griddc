import pandapower as pp, numpy as np, pandas as pd, networkx as nx
net = pp.from_json('network.json'); gens=pd.read_csv('generators.csv'); lim=pd.read_csv('limits.csv')
Ltot=net.load.p_mw.sum(); pmax=gens.p_max_mw.values; Pt=pmax.sum(); nbus=len(net.bus)
def build_net(Pdc,outage=None):
    n=pp.from_json('network.json'); n.gen=n.gen.iloc[0:0]; n.sgen=n.sgen.iloc[0:0]
    p=pmax*(Ltot+Pdc)/Pt; agg={}
    for g,b in zip(p,gens.bus): agg[int(b)]=agg.get(int(b),0.0)+float(g)
    for b,v in agg.items(): pp.create_sgen(n,b,p_mw=v)
    n.load.loc[n.load.bus==2,'p_mw']+=Pdc
    if outage:
        kind,idx=outage.split('_'); idx=int(idx)
        if kind=='line': n.line.loc[idx,'in_service']=False
        else: n.trafo.loc[idx,'in_service']=False
    return n
def flows(Pdc,outage=None):
    n=build_net(Pdc,outage); pp.rundcpp(n); out={}
    for r in lim.itertuples():
        if r.branch_id==outage: continue
        idx=int(r.branch_id.split('_')[1])
        out[r.branch_id]= float(n.res_line.p_from_mw.iloc[idx]) if r.branch_id.startswith('line') else float(n.res_trafo.p_hv_mw.iloc[idx])
    return n,out
branches=lim.branch_id.tolist()
def check(Pdc):
    worst=[]
    n,f=flows(Pdc)
    for r in lim.itertuples(): worst.append((abs(f[r.branch_id])/r.normal_mw, r.branch_id, None))
    for k in branches:
        if k=='line_9': continue
        n,f=flows(Pdc,k)
        for r in lim.itertuples():
            if r.branch_id==k: continue
            worst.append((abs(f[r.branch_id])/r.emergency_mw, r.branch_id, k))
    worst.sort(reverse=True)
    return worst
for P in [106.807384, 106.85, 106.0]:
    w=check(P)
    print('Pdc',P)
    for x in w[:4]: print('   ',round(x[0],6),x[1],x[2])
n,f=flows(106.807384)
print('pl_mw line', n.res_line.pl_mw.abs().max(), 'trafo', n.res_trafo.pl_mw.abs().max() if 'pl_mw' in n.res_trafo else '')
print('ext grid', n.res_ext_grid.p_mw.values, 'trafo res', n.res_trafo[['pl_mw']].abs().max().values if 'pl_mw' in n.res_trafo.columns else '')
print('gen ratio', (Ltot+106.807384)/Pt)