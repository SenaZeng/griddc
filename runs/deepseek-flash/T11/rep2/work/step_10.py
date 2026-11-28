import pandapower as pp, numpy as np, pandas as pd, scipy.sparse as sp, scipy.sparse.linalg as spl
net=pp.from_json('network.json'); pp.rundcpp(net)
ppci=net['_ppc']['internal']
Bbus=sp.csr_matrix(ppci['Bbus']); Bf=sp.csr_matrix(ppci['Bf'])
nb,nl=ppci['bus'].shape[0], ppci['branch'].shape[0]
ref=12; nonref=[i for i in range(nb) if i!=ref]
Bred=Bbus[nonref][:,nonref].tocsc()
def ptdf_col(e):  # injection 1 MW at bus e (0 elsewhere) -> flows
    b=np.zeros(nb); b[nonref]= -Bbus[nonref][:,e].toarray().ravel() if e!=ref else 0
    # Bbus*theta = P ; with ref removed
    if e==ref:
        v=np.zeros(nb)
    else:
        rhs=-Bbus[nonref][:,e].toarray().ravel()
        sol=spl.spsolve(Bred, rhs)
        v=np.zeros(nb); v[nonref]=sol
    return (Bf@v).ravel()
PTDF=np.array([ptdf_col(e) for e in range(nb)]).T  # nl x nb
print(PTDF.shape, np.abs(PTDF[:,ref]).max())
np.save('ptdf.npy',PTDF)
gens=pd.read_csv('generators.csv'); lim=pd.read_csv('limits.csv'); lp=pd.read_csv('load_profile.csv')
br=ppci['branch']
order=[(('line_%d'%i) if i<len(net.line) else ('trafo_%d'%(i-len(net.line))), int(br[i,0]), int(br[i,1])) for i in range(nl)]
print(all(order[int(r.branch_id.split('_')[1])][0]==r.branch_id and order[int(r.branch_id.split('_')[1])][1]==r.from_bus and order[int(r.branch_id.split('_')[1])][2]==r.to_bus for r in lim.itertuples()))
print(order[32:])