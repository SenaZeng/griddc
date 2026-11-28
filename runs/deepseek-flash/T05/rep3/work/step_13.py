import pandapower as pp, numpy as np, pandas as pd, networkx as nx, json, pickle
net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv'); lim = pd.read_csv('limits.csv')
loads0 = net.load[['bus','p_mw']].copy()
Ltot=loads0.p_mw.sum(); pmax=gens.p_max_mw.values; Pt=pmax.sum(); nbus=len(net.bus)
br = lim.branch_id.tolist()
def branch_buses(bid):
    idx=int(bid.split('_')[1])
    if bid.startswith('line'): r=net.line.loc[idx]; return int(r.from_bus), int(r.to_bus)
    r=net.trafo.loc[idx]; return int(r.hv_bus), int(r.lv_bus)
edges = {b:branch_buses(b) for b in br}
def build_net(Pdc, outage=None):
    n = pp.from_json('network.json')
    n.gen = n.gen.iloc[0:0]; n.sgen = n.sgen.iloc[0:0]
    p = pmax*(Ltot+Pdc)/Pt
    agg={}
    for g,b in zip(p, gens.bus): agg[int(b)]=agg.get(int(b),0.0)+float(g)
    for b,v in agg.items(): pp.create_sgen(n,b,p_mw=v)
    n.load.loc[n.load.bus==2,'p_mw'] += Pdc
    if outage is not None:
        kind,idx=outage.split('_'); idx=int(idx)
        if kind=='line': n.line.loc[idx,'in_service']=False
        else: n.trafo.loc[idx,'in_service']=False
    return n
def connected(outage):
    if outage is None: return True
    G=nx.Graph(); G.add_nodes_from(range(nbus))
    for b,(f,t) in edges.items():
        if b!=outage: G.add_edge(f,t)
    return nx.is_connected(G)
def flows(Pdc, outage=None):
    n=build_net(Pdc,outage); pp.rundcpp(n); out={}
    for r in lim.itertuples():
        bid=r.branch_id
        if bid==outage: continue
        idx=int(bid.split('_')[1])
        out[bid]= float(n.res_line.p_from_mw.iloc[idx]) if bid.startswith('line') else float(n.res_trafo.p_hv_mw.iloc[idx])
    return out
valid=[b for b in br if connected(b)]
topos=[None]+valid
P1,P2 = 0.0, 100.0
data={}
for k in topos:
    data[k]=(flows(P1,k), flows(P2,k))
# constraints: list of (branch, outage, a, c)
cons=[]
for k in topos:
    fa,fb = data[k]
    for b in fa:
        a=fa[b]; c=(fb[b]-fa[b])/(P2-P1)
        cons.append((b,k,a,c))
# limits
def limit_for(b,k):
    r=lim[lim.branch_id==b].iloc[0]
    return r.normal_mw if k is None else r.emergency_mw
ub = []
best = (np.inf, None)
for (b,k,a,c) in cons:
    L=limit_for(b,k)
    # |a+c*Pdc| <= L
    for tgt in (L,-L):
        # a+c*Pdc = tgt -> Pdc
        if abs(c)>1e-12:
            P=(tgt-a)/c
            # check direction: is constraint violated for larger Pdc?
            if c>0 and tgt==L: ub.append((P,(b,k,'+')))
            if c<0 and tgt==-L: ub.append((P,(b,k,'-')))
        else:
            pass
genlim = Pt-Ltot
ub.append((genlim,('generation_adequacy',None,'gen')))
ub.sort(key=lambda x:x[0])
print('binding candidates:')
for P,info in ub[:8]: print(round(P,6), info)
pickle.dump({'data':data,'ub':ub,'Ltot':Ltot,'Pt':Pt,'pmax':pmax,'gens':gens,'lim':lim,'topos':topos}, open('state.pkl','wb'))