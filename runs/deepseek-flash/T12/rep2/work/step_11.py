import pandapower as pp, pandas as pd, numpy as np
net0 = pp.from_json('network.json')
nb=len(net0.bus); nl=len(net0.line); nt=len(net0.trafo)
Hs = dict(np.load('Hs.npz'))
gen = pd.read_csv('generators.csv')
print("total pmax", gen.p_max_mw.sum())
gfrac = np.zeros(nb)
for _,r in gen.iterrows(): gfrac[int(r.bus)] += r.p_max_mw/gen.p_max_mw.sum()
print("gfrac sum", gfrac.sum())
load = np.zeros(nb)
for _,r in net0.load.iterrows(): load[int(r.bus)] += r.p_mw
print("load sum", load.sum())
np.savez('model.npz', gfrac=gfrac, load=load)

# verify
h=0.9; Pc=157.3
L=h*load.sum()
p = gfrac*(L+Pc) - load*h
p[7] -= Pc
print("sum p", p.sum())
H=Hs['none']
f = H@p
# actual run
n=net0.deepcopy()
n.load['p_mw']=n.load.p_mw*h
# set gens
n.gen['p_mw']=0.0; n.sgen['p_mw']=0.0
for _,r in gen.iterrows():
    gid=r.gen_id
    val = r.p_max_mw/gen.p_max_mw.sum()*(L+Pc)
    if gid.startswith('sgen'): n.sgen.loc[int(gid.split('_')[1]),'p_mw']=val
    elif gid.startswith('gen'): n.gen.loc[int(gid.split('_')[1]),'p_mw']=val
    else: print("ext grid share", val)
pp.create_load(n,7,p_mw=Pc)
pp.rundcpp(n)
fa=np.concatenate([n.res_line.sort_index().p_from_mw.values, n.res_trafo.sort_index().p_hv_mw.values])
print(np.abs(fa-f).max())
print(np.c_[fa,f].round(3))
