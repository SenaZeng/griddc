import pandapower as pp, numpy as np, pandas as pd
from pandapower.pypower.makeBdc import makeBdc
net = pp.from_json('network.json')
pp.rundcpp(net)
ppc = net._ppc
br = ppc['branch']; bus = ppc['bus']
nb = bus.shape[0]; nl = br.shape[0]
Bbus,Bf,_,_,_ = makeBdc(bus,br)
Bbus=np.array(Bbus.todense()); Bf=np.array(Bf.todense())
base=ppc['baseMVA']

def ptdf(idx):
    Bb = Bbus[np.ix_(idx,idx)]
    Bff = Bf[idx,:]
    ns=[i for i in range(nb) if i!=0]
    inv=np.linalg.inv(Bb[np.ix_(ns,ns)])
    M=np.zeros((len(idx),nb))
    M[:,ns]=Bff[:,ns]@inv
    return M

allidx=list(range(nl))
M=ptdf(allidx)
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
print('sum inj',p_inj.sum())
print('mine',np.round(flows[:6],3))
print('pp  ',np.round(net.res_line.p_from_mw.values[:6],3))
print('mine tr',np.round(flows[33:],3))
print('pp tr  ',np.round(net.res_trafo.p_hv_mw.values,3))
