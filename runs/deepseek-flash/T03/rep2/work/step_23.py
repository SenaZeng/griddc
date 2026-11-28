import pandapower as pp, numpy as np, pandas as pd
net=pp.from_json('network.json'); gens=pd.read_csv('generators.csv')
Sb=net.sn_mva; P=gens.p_max_mw.sum(); L=net.load.p_mw.sum()
for e in ['gen','sgen','ext_grid']: net[e].p_mw=0.0
for _,r in gens.iterrows():
    p=r.gen_id.split('_'); i=int(p[-1]); net['_'.join(p[:-1])].at[i,'p_mw']=r.p_max_mw/P*L
pp.rundcpp(net)
vad=net.res_bus.va_degree.values
x0=net.line.x_ohm_per_km[0]*net.line.length_km[0]*Sb/net.bus.vn_kv[0]**2
print('line0 x_pu',x0,'flow',net.res_line.p_from_mw[0],'expected dv(deg)',net.res_line.p_from_mw[0]/Sb*x0*180/np.pi,'actual dv(deg)',vad[0]-vad[1])
print('bus power balance check:')
p=np.zeros(len(net.bus))
for i,r in net.res_line.iterrows():
    p[r.from_bus]-=r.p_from_mw; p[r.to_bus]+=r.p_from_mw
for i,r in net.res_trafo.iterrows():
    p[r.hv_bus]-=r.p_hv_mw; p[r.lv_bus]+=r.p_lv_mw
print(np.round(p,3))
print(np.round(net.res_gen.p_mw.sum()+net.res_sgen.p_mw.sum()+net.res_ext_grid.p_mw.sum()-net.res_load.p_mw.sum(),6))
print('va_degree range',vad.min(),vad.max())
