import pandapower as pp, pandas as pd, numpy as np, json
net=pp.from_json('network.json')
gen=pd.read_csv('generators.csv'); lim=pd.read_csv('limits.csv')
lp=pd.read_csv('load_profile.csv')
Pmax=gen.p_max_mw.values; Psum=Pmax.sum()
print('Psum',Psum,'sum load',net.load.p_mw.sum())

# map unit rows
units=[]
for _,r in gen.iterrows():
    gid=r.gen_id; pm=r.p_max_mw
    if gid.startswith('gen_'): units.append(('gen',int(gid.split('_')[1]),r.bus,pm))
    elif gid.startswith('sgen_'): units.append(('sgen',int(gid.split('_')[1]),r.bus,pm))
    elif gid.startswith('ext_grid_'): units.append(('ext_grid',int(gid.split('_')[1]),r.bus,pm))
for u in units: print(u)
