import pandapower as pp, numpy as np, pandas as pd, copy
net = pp.from_json('network.json')
A0=np.load('A_base.npy')
gens = pd.read_csv('generators.csv')
loadbus = net.load.bus.values; loadp = net.load.p_mw.values
NB=24
# random dispatch
rng=np.random.default_rng(0)
p = rng.uniform(0,1,len(gens))*gens.p_max_mw.values
dc = 100.0
tot = loadp.sum()+dc
p = p * tot/p.sum()*0.99
Pg = np.zeros(NB)
for gid,bus in zip(gens.gen_id, gens.bus):
    pass
# bus injection
P = np.zeros(NB)
for (_,r) in gens.iterrows():
    P[r.bus]+=p[r.name]
P -= np.bincount(loadbus, weights=loadp, minlength=NB)
P[1] -= dc
print('sum P',P.sum())
f_pred = A0@P
# direct
net2=copy.deepcopy(net)
gen_mask = gens.gen_id.str.startswith('gen_')
sgen_mask = gens.gen_id.str.startswith('sgen_')
eg_mask = gens.gen_id.str.startswith('ext_grid')
for i in net2.gen.index:
    net2.gen.at[i,'p_mw']=p[gens.index[gens.gen_id==f'gen_{i}'][0]]
for i in net2.sgen.index:
    net2.sgen.at[i,'p_mw']=p[gens.index[gens.gen_id==f'sgen_{i}'][0]]
net2.load.at[1,'p_mw']=net2.load.at[1,'p_mw']+dc
pp.rundcpp(net2)
f_dir=np.concatenate([net2.res_line.p_from_mw.values, net2.res_trafo.p_hv_mw.values])
print('max err', abs(f_pred-f_dir).max())
