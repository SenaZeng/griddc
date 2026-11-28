import pandapower as pp, numpy as np, pandas as pd
from pandapower.pypower.idx_brch import F_BUS,T_BUS,BR_X,TAP,BR_STATUS
from pandapower.pypower.makeBdc import makeBdc
net = pp.from_json('network.json')
pp.rundcpp(net)
ppc=net._ppc; br=ppc['branch']; bus=ppc['bus']
nb=bus.shape[0]; nl=br.shape[0]
f=br[:,F_BUS].astype(int); t=br[:,T_BUS].astype(int)
x=br[:,BR_X]; tap=np.where(br[:,TAP]==0,1.0,br[:,TAP])
b=1.0/(x*tap)
def build(idx):
    C=np.zeros((len(idx),nb))
    for k,i in enumerate(idx):
        C[k,f[i]]=1.0; C[k,t[i]]=-1.0
    Bf=b[idx][:,None]*C
    Bbus=C.T@Bf
    return C,Bf,Bbus
def ptdf(idx, slack=0):
    C,Bf,Bbus=build(idx)
    ns=[i for i in range(nb) if i!=slack]
    inv=np.linalg.inv(Bbus[np.ix_(ns,ns)])
    M=np.zeros((len(idx),nb))
    M[:,ns]=Bf[:,ns]@inv
    return M
M=ptdf(list(range(nl)))
load_bus=np.zeros(nb)
for _,r in net.load.iterrows():
    if r.in_service: load_bus[int(r.bus)]+=r.p_mw
gens=pd.read_csv('generators.csv')
rng=np.random.default_rng(0)
g=rng.uniform(0,1,len(gens))*gens.p_max_mw.values
p_inj=-load_bus.copy()
for i,r in gens.iterrows():
    p_inj[int(r.bus)]+=g[i]
flows=M@p_inj
print(np.round(flows[:6],3)); print(np.round(net.res_line.p_from_mw.values[:6],3))
print(np.round(flows[33:],3)); print(np.round(net.res_trafo.p_hv_mw.values,3))
np.save('M.npy',M)
