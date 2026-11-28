import pandapower as pp, numpy as np, pandas as pd
net=pp.from_json('network.json'); gens=pd.read_csv('generators.csv')
P=gens.p_max_mw.sum(); L=net.load.p_mw.sum()
for e in ['gen','sgen','ext_grid']: net[e].p_mw=0.0
for _,r in gens.iterrows():
    p=r.gen_id.split('_'); i=int(p[-1]); net['_'.join(p[:-1])].at[i,'p_mw']=r.p_max_mw/P*L
pp.rundcpp(net)
ppc=net._ppc
print(list(ppc.keys()), list(ppc['branch'].dtype.names))
print(ppc['branch']['br_x'][:6], ppc['branch']['br_r'][:2])
print('tap',ppc['branch']['tap'][:6])
print('V',np.round(ppc['internal']['V'][:4],5))
print('va_deg',np.round(net.res_bus.va_degree[:4].values,5))
Br=ppc['internal']['branch']; print(type(Br), Br.shape if hasattr(Br,'shape') else '')
print(Br[:2] if isinstance(Br,np.ndarray) else '')
