import pandapower as pp, pandas as pd, numpy as np
net=pp.from_json('network.json')
gens=pd.read_csv('generators.csv')
print(gens.p_max_mw.sum())
base_load=net.load.p_mw.values.copy()
L0=base_load.sum()
Pm=gens.p_max_mw.sum()
print('L0',L0,'Pm',Pm)

# map csv rows -> (element table, index)
def keys(g):
    n,b=g.gen_id.rsplit('_',1)
    return n,int(b)
sets={}
for _,r in gens.iterrows():
    n,i=keys(r)
    t={'gen':'gen','sgen':'sgen','ext_grid':'ext_grid'}[n]
    sets.setdefault(t,[]).append((i,r.bus,r.p_max_mw))

def solve(h,D,use_pp=True):
    net=pp.from_json('network.json')
    net.load['p_mw']=h*base_load
    net.load.loc[len(net.load)]=None
    return net
print(sets)
