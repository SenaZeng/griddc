import pandapower as pp, pandas as pd, numpy as np, networkx as nx, time
net0 = pp.from_json('network.json'); nb=len(net0.bus); nl=len(net0.line); nt=len(net0.trafo)

def build(nbase):
    n=nbase.deepcopy()
    n.load['p_mw']=0.0; n.sgen['p_mw']=0.0; n.gen['p_mw']=0.0
    idx=[]
    for b in range(nb): idx.append(pp.create_sgen(n,b,p_mw=0.0))
    return n, idx

def Hmat(n, idx, branch_out=None):
    n=n.deepcopy()
    if branch_out is not None:
        typ,k=branch_out
        if typ=='line': n.line.at[k,'in_service']=False
        else: n.trafo.at[k,'in_service']=False
    H=np.zeros((nl+nt,nb))
    for b in range(nb):
        n.sgen['p_mw']=0.0
        n.sgen.at[idx[b],'p_mw']=1.0
        pp.rundcpp(n)
        H[:,b]=np.concatenate([n.res_line.sort_index().p_from_mw.values, n.res_trafo.sort_index().p_hv_mw.values])
    return H

nbase, idx = build(net0)
t0=time.time()
Hs={'none':Hmat(nbase,idx)}
for k in range(nl):
    if k==9: continue
    Hs[f'line_{k}']=Hmat(nbase,idx,('line',k))
for k in range(nt):
    Hs[f'trafo_{k}']=Hmat(nbase,idx,('trafo',k))
np.savez('Hs.npz', **Hs)
print("done", time.time()-t0, list(Hs.keys())[:5], len(Hs))

m=np.load('model.npz'); gfrac=m['gfrac']; load=m['load']
h=0.9; Pc=157.3; L=h*load.sum()
p = gfrac*(L+Pc)-load*h; p[7]-=Pc
f=Hs['none']@p
n=net0.deepcopy(); n.load['p_mw']=n.load.p_mw*h; n.sgen['p_mw']=0.0; n.gen['p_mw']=0.0
for b in range(nb): pp.create_sgen(n,b,p_mw=gfrac[b]*(L+Pc))
pp.create_load(n,7,p_mw=Pc); pp.rundcpp(n)
fa=np.concatenate([n.res_line.sort_index().p_from_mw.values, n.res_trafo.sort_index().p_hv_mw.values])
print("base maxdiff", np.abs(fa-f).max())
# cont check
Hc=Hs['line_0']
n2=net0.deepcopy(); n2.line.at[0,'in_service']=False
n2.load['p_mw']=n2.load.p_mw*h; n2.sgen['p_mw']=0.0; n2.gen['p_mw']=0.0
for b in range(nb): pp.create_sgen(n2,b,p_mw=gfrac[b]*(L+Pc))
pp.create_load(n2,7,p_mw=Pc); pp.rundcpp(n2)
f2=np.concatenate([n2.res_line.p_from_mw.values, n2.res_trafo.sort_index().p_hv_mw.values])
print("cont maxdiff", np.abs(f2-Hc@p).max())
