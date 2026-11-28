import numpy as np, pandas as pd, pandapower as pp, networkx as nx, pickle
net=pp.from_json('network.json'); pp.rundcpp(net)
ppci=net['_ppc']['internal']; branch=ppci['branch']; nb=ppci['bus'].shape[0]; nl=branch.shape[0]
Cft=ppci['Cft'].toarray(); x=branch[:,3]; tap=branch[:,8]
b=1/(x*tap)
bf=branch[:,0].astype(int); bt=branch[:,1].astype(int)
def ptdf(bsel, ref=0):
    Cf=Cft[bsel]; bb=b[bsel]
    Bf=np.diag(bb)@Cf
    Bbus=Cf.T@np.diag(bb)@Cf
    nr=[i for i in range(nb) if i!=ref]
    P=np.zeros((len(bsel),nb)); P[:,nr]=Bf[:,nr]@np.linalg.inv(Bbus[np.ix_(nr,nr)])
    return P
P0=ptdf(list(range(nl)))
# validate with pandapower single injection
net2=pp.from_json('network.json'); net2.load['p_mw']=0; net2.sgen['p_mw']=0; net2.gen['p_mw']=0
pp.create_sgen(net2,5,p_mw=100.0); pp.create_load(net2,8,p_mw=100.0); pp.rundcpp(net2)
sim=np.concatenate([net2.res_line.p_from_mw.values, net2.res_trafo.p_hv_mw.values])
e=np.zeros(nb); e[5]=100; e[8]=-100
print("single inj err:", np.abs(sim-P0@e).max())
Ps={}; island=[]
for k in range(nl):
    bsel=[i for i in range(nl) if i!=k]
    G=nx.Graph(); G.add_nodes_from(range(nb))
    for i in bsel: G.add_edge(bf[i],bt[i])
    if nx.number_connected_components(G)>1: island.append(k)
    else: Ps[k]=ptdf(bsel)
print("island:", island, [str(net.line.index[k]) if k<33 else 'trafo_%d'%(k-33) for k in island])
pickle.dump(dict(P0=P0,Ps=Ps,island=island,b=b,bf=bf,bt=bt,nl=nl,nb=nb),open('model.pkl','wb'))