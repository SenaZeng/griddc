import numpy as np, pandas as pd, pandapower as pp, networkx as nx, pickle
net=pp.from_json('network.json'); pp.rundcpp(net)
ppci=net['_ppc']['internal']
branch=ppci['branch']; nb=ppci['bus'].shape[0]; nl=branch.shape[0]
br_f=branch[:,0].astype(int); br_t=branch[:,1].astype(int); x=branch[:,3]
Cft=np.zeros((nl,nb))
for k in range(nl): Cft[k,br_f[k]]=1; Cft[k,br_t[k]]=-1
b=1/x
def make_ptdf(bsel, ref=0):
    Cf=Cft[bsel]; bb=b[bsel]
    Bf=np.diag(bb)@Cf            # nl_ x nb
    Bbus=Cf.T@np.diag(bb)@Cf     # nb x nb
    nonref=[i for i in range(nb) if i!=ref]
    Bred=Bbus[np.ix_(nonref,nonref)]
    P=np.zeros((len(bsel),nb))
    P[:,nonref]=Bf[:,nonref]@np.linalg.inv(Bred)
    return P
PTDF0=make_ptdf(list(range(nl)))
PTDFs={}; island=[]
for k in range(nl):
    bsel=[i for i in range(nl) if i!=k]
    G=nx.Graph(); G.add_nodes_from(range(nb))
    for i in bsel: G.add_edge(br_f[i],br_t[i])
    if nx.number_connected_components(G)>1: island.append(k)
    else: PTDFs[k]=make_ptdf(bsel)
lim=pd.read_csv('limits.csv')
print("islanding outages:", [lim.branch_id[k] for k in island])
print("nj obs:", nl, "non-island:", len(PTDFs))
pickle.dump(dict(PTDF0=PTDF0, PTDFs=PTDFs, island=island, br_f=br_f, br_t=br_t, nl=nl, nb=nb), open('model.pkl','wb'))
# sanity: compare PTDF0 flow with pandapower for random injections
rng=np.random.default_rng(0)
pinj=rng.normal(size=nb)-0.0; pinj-=pinj.mean()
print("base flows sample:", PTDF0@pinj)
# pandapower check: set net injections
net2=pp.from_json('network.json')
net2.load['p_mw']=0; net2.sgen['p_mw']=0; net2.gen['p_mw']=0; net2.ext_grid['vm_pu']=1.02
# use pp.create_load for negative injections at buses
for i in range(nb):
    pp.create_sgen(net2, i, p_mw=-pinj[i])
pp.rundcpp(net2)
pf=net2.res_line.p_from_mw.values; pt=net2.res_trafo.p_hv_mw.values
sim=np.concatenate([pf,pt])
print("max diff:", np.abs(sim-(PTDF0@pinj)).max())