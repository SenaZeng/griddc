import pandapower as pp, numpy as np, pandas as pd
from pandapower.pypower.makeBdc import makeBdc
from pandapower.pypower.idx_brch import F_BUS,T_BUS,BR_X,TAP
net = pp.from_json('network.json')
pp.rundcpp(net)
ppc = net._ppc
br = ppc['branch']; bus=ppc['bus']; nb=len(bus); nl=br.shape[0]
base = ppc['baseMVA']
Bbus,Bf,Pbusinj,Pfinj,Cft = makeBdc(bus,br)
Bbus = np.array(Bbus.todense()); Bf=np.array(Bf.todense())
print(Bbus.shape, Bf.shape)

def ptdf(mask):
    # mask: boolean of in-service branches
    idx=np.where(mask)[0]
    Bb = Bbus[np.ix_(idx,idx)]
    Bff = Bf[idx,:]
    # slack = 0
    ns=[i for i in range(nb) if i!=0]
    inv = np.linalg.inv(Bb[np.ix_(ns,ns)])
    M = np.zeros((len(idx), nb))
    M[:,ns] = Bff[:,ns] @ inv
    return idx, M

idx, M = ptdf(np.ones(nl,bool))
# loads per bus
load_bus = np.zeros(nb)
for _,r in net.load.iterrows():
    if r.in_service: load_bus[int(r.bus)] += r.p_mw
# test random dispatch
gens = pd.read_csv('generators.csv')
rng=np.random.default_rng(0)
g = rng.uniform(0,1,len(gens))*gens.p_max_mw.values
d=0.0
p_inj = -load_bus.copy()
for i,r in gens.iterrows():
    p_inj[int(r.bus)] += g[i]
p_inj[1] -= d
flows = M @ p_inj
print('sum inj', p_inj.sum())
print('my flows', flows[:6], flows[33:])
print('pp flows', net.res_line.p_from_mw.values[:6], net.res_trafo.p_hv_mw.values)
