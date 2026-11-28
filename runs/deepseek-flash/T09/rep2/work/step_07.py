import pandapower as pp, numpy as np, pandas as pd, json
import pandapower.create as pc
net = pp.from_json('network.json')
lim = pd.read_csv('limits.csv')
nb = len(net.bus); nbr = len(net.line)+len(net.trafo)
net2 = net.deepcopy()
net2.load['p_mw'] = 0.0
net2.gen['in_service'] = False
net2.sgen['in_service'] = False
idx = [pc.create_sgen(net2, b, p_mw=0.0) for b in range(nb)]
def flows():
    pp.rundcpp(net2, check_connectivity=False)
    return np.concatenate([net2.res_line.p_from_mw.values, net2.res_trafo.p_hv_mw.values])
A = np.zeros((nbr, nb))
for b in range(nb):
    for j in idx: net2.sgen.at[j,'p_mw']=0.0
    net2.sgen.at[idx[b],'p_mw']=1.0
    A[:,b] = flows()
np.save('A.npy', A)
rng=np.random.default_rng(0)
p=rng.normal(size=nb); p-=p.mean()
for j in idx: net2.sgen.at[j,'p_mw']=0.0
for b in range(nb): net2.sgen.at[idx[b],'p_mw']=p[b]
print('lin err', np.abs(flows() - A@p).max())
print('A[:,12] max', np.abs(A[:,12]).max())
# check row sums
print('rowsum max', np.abs(A.sum(axis=1)).max())
np.save('nbr.npy', np.array([nbr]))
