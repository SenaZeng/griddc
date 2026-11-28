import pandapower as pp, numpy as np, pandas as pd
net=pp.from_json('network.json'); gens=pd.read_csv('generators.csv')
P=gens.p_max_mw.sum(); L=net.load.p_mw.sum()
for e in ['gen','sgen','ext_grid']: net[e].p_mw=0.0
for _,r in gens.iterrows():
    p=r.gen_id.split('_'); i=int(p[-1]); net['_'.join(p[:-1])].at[i,'p_mw']=r.p_max_mw/P*L
pp.rundcpp(net)
ppc=net._ppc
print('baseMVA',ppc['baseMVA'])
br=ppc['internal']['branch']; print(br[['br_x']].head(12).T)
va=ppc['internal']['Va'] if 'Va' in ppc['internal'] else None
print(np.round(ppc['internal']['V'],4)[:5] if 'V' in ppc['internal'] else '')
print(np.round(net.res_bus.va_degree[:6].values,4))
print('res_line p',np.round(net.res_line.p_from_mw.values[:4],4))
