import pandapower as pp, pandas as pd, numpy as np, networkx as nx, time
net0 = pp.from_json('network.json')
nb=len(net0.bus); nl=len(net0.line); nt=len(net0.trafo)
lim = pd.read_csv('limits.csv')

def build(nbase):
    n = nbase.deepcopy()
    n.load['p_mw']=0.0; n.sgen['p_mw']=0.0; n.gen['p_mw']=0.0
    for b in range(nb):
        pp.create_sgen(n, b, p_mw=0.0)
    return n

def Hmat(n, branch_out=None):
    """flows (nl+nt rows, nb cols) for unit injections; branch_out = ('line',k) or ('trafo',k)"""
    n = n.deepcopy()
    if branch_out is not None:
        typ,k = branch_out
        if typ=='line': n.line.at[k,'in_service']=False
        else: n.trafo.at[k,'in_service']=False
    H=np.zeros((nl+nt, nb))
    sg_idx = n.sgen.index
    for b in range(nb):
        n.sgen['p_mw']=0.0
        n.sgen.loc[sg_idx[b],'p_mw']=1.0
        pp.rundcpp(n)
        H[:,b]=np.concatenate([n.res_line.sort_index().p_from_mw.values, n.res_trafo.sort_index().p_hv_mw.values])
    return H

t0=time.time()
nbase = build(net0)
# connectivity check for base
G = nx.Graph()
for k,r in net0.line.iterrows(): G.add_edge(r.from_bus,r.to_bus)
for k,r in net0.trafo.iterrows(): G.add_edge(r.hv_bus,r.lv_bus)
print("connected:", nx.is_connected(G))
conts=[None]
skipped=[]
for k in range(nl):
    n=nbase.deepcopy(); n.line.at[k,'in_service']=False
    G2=G.copy()
    r=net0.line.loc[k]; G2.remove_edge(r.from_bus,r.to_bus) if G2.number_of_edges(r.from_bus,r.to_bus)==1 else None
    # careful: parallel edges - use multigraph
    conts.append(('line',k))
for k in range(nt):
    conts.append(('trafo',k))
# use multigraph for connectivity
MG = nx.MultiGraph()
for k,r in net0.line.iterrows(): MG.add_edge(r.from_bus,r.to_bus,key=('line',k))
for k,r in net0.trafo.iterrows(): MG.add_edge(r.hv_bus,r.lv_bus,key=('trafo',k))
ok_conts=[]
for c in conts:
    if c is None: ok_conts.append(None); continue
    G2=MG.copy(); G2.remove_edge(*MG.edges(keys=True) and [] ) if False else None
    if c[0]=='line':
        r=net0.line.loc[c[1]]; G2.remove_edge(r.from_bus,r.to_bus,key=c)
    else:
        r=net0.trafo.loc[c[1]]; G2.remove_edge(r.hv_bus,r.lv_bus,key=c)
    if nx.is_connected(G2): ok_conts.append(c)
    else: skipped.append(c)
print("considered contingencies:",len(ok_conts),"skipped(disconnect):",skipped)
np.save('conts.npy', np.array([0 if c is None else (1 if c[0]=='line' else 2) for c in ok_conts]))
Hs={}
Hs['none']=Hmat(nbase,None)
for c in ok_conts:
    if c is None: continue
    Hs[f"{c[0]}_{c[1]}"]=Hmat(nbase,c)
np.savez('Hs.npz', **{k:v for k,v in Hs.items()})
print("time",time.time()-t0, len(Hs))
