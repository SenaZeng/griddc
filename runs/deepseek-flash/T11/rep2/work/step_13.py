import numpy as np, pandas as pd, pandapower as pp, networkx as nx, scipy.sparse as sp, scipy.sparse.linalg as spl
net=pp.from_json('network.json'); pp.rundcpp(net)
ppci=net['_ppc']['internal']
branch=ppci['branch']; nb=branch.max()  # not reliable
nb=ppci['bus'].shape[0]; nl=branch.shape[0]
f=int(nb)
br_f=branch[:,0].astype(int); br_t=branch[:,1].astype(int); x=branch[:,3]
Cft=np.zeros((nl,nb))
for k in range(nl):
    Cft[k,br_f[k]]=1; Cft[k,br_t[k]]=-1
b=1/x
def make_ptdf(bsel, ref=0):
    nl_=len(bsel)
    Cf=Cft[bsel]; bb=b[bsel]
    Bf=Cf.T@np.diag(bb)   # nb x nl_
    Bbus=Cf.T@np.diag(bb)@Cf
    nonref=[i for i in range(nb) if i!=ref]
    Bred=Bbus[np.ix_(nonref,nonref)]
    P=np.zeros((nl_,nb))
    P[:,nonref]=Bf[:,nonref]@np.linalg.inv(Bred)
    return P, Bbus
PTDF0,_=make_ptdf(list(range(nl)))
np.save('Cft.npy',Cft); np.save('x.npy',x)
# connectivity check
br_from=pd.read_csv('limits.csv')
iss=[]; island=[]
PTDFs={}
for k in range(nl):
    bsel=[i for i in range(nl) if i!=k]
    G=nx.Graph(); G.add_nodes_from(range(nb))
    for i in bsel: G.add_edge(br_f[i],br_t[i])
    if nx.number_connected_components(G)>1:
        island.append(k); PTDFs[k]=None
    else:
        PTDFs[k],_=make_ptdf(bsel)
print("islanding outages:", [(k, lim_id) for k in island for lim_id in [br_from.branch_id[k]]])
np.save('ptdf0.npy',PTDF0)
import pickle; pickle.dump(PTDFs, open('ptdfs.pkl','wb'))
print(len(island), nl)