import pandapower as pp, numpy as np, pandas as pd, json
net = pp.from_json('network.json')
lim = pd.read_csv('limits.csv')
gen = pd.read_csv('generators.csv')
nb = len(net.bus)

net2 = net.deepcopy()
net2.load['p_mw'] = 0.0
net2.gen['in_service'] = False
net2.sgen['in_service'] = False
# dummy sgens
import pandapower.create as pc
idx = [pc.create_sgen(net2, b, p_mw=0.0) for b in range(nb)]

def flows():
    pp.rundcpp(net2, check_connectivity=False)
    fl = np.concatenate([net2.res_line.p_from_mw.values, net2.res_trafo.p_hv_mw.values])
    return fl

A = np.zeros((nb+5, nb))
for b in range(nb):
    for j in idx: net2.sgen.at[j,'p_mw']=0.0
    net2.sgen.at[idx[b],'p_mw']=1.0
    A[:,b] = flows()
print(np.round(A[:,:3],4))
print('max |A[br,12]|', np.abs(A[:,12]).max())
np.save('A.npy', A)
# also test linearity with random injection
rng=np.random.default_rng(0)
p=rng.normal(size=nb); p-=p.mean()
for j in idx: net2.sgen.at[j,'p_mw']=0.0
for b in range(nb): net2.sgen.at[idx[b],'p_mw']=p[b]
f1=flows()
print('lin err', np.abs(f1 - A@p).max())
print('base sum check')
