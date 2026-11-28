import pandapower as pp, pandas as pd, numpy as np, pickle

with open('coeffs.pkl','rb') as f: coeffs=pickle.load(f)
out=coeffs['outages']['line_0']
for b in ['line_9','line_12','line_13','line_14','line_16','line_17']:
    typ,idx=b.split('_')[0],int(b.split('_')[1])
    bg=out['bg_line'][idx] if typ=='line' else out['bg_trafo'][idx]
    dc=out['dc_line'][idx] if typ=='line' else out['dc_trafo'][idx]
    print(b,'bg',bg,'dc',dc)

# Let's run one PF manually to verify p_from_mw vs maybe p_to_mw
net=pp.from_json('network.json')
gens=pd.read_csv('generators.csv')
Ptot=gens.p_max_mw.sum(); Bg=net.load.p_mw.sum()
gen_pmax=net.gen.max_p_mw.values.astype(float); sgen_pmax=net.sgen.max_p_mw.values.astype(float)
net.gen['min_p_mw']=0; net.sgen['min_p_mw']=0; net.ext_grid['min_p_mw']=-1e9; net.ext_grid['max_p_mw']=1e9
s=Bg/Ptot
net.gen.p_mw=gen_pmax*s; net.sgen.p_mw=sgen_pmax*s
net.line.at[0,'in_service']=False
pp.rundcpp(net, trafo_model='pi', calculate_voltage_angles=True)
print('line_0 out results:')
print(net.res_line[['p_from_mw','p_to_mw','pl_mw']].head(20).to_string())
print('line 12 flow', net.res_line.loc[12,'p_from_mw'], net.res_line.loc[12,'p_to_mw'])
print('ext_grid p', net.res_ext_grid.p_mw.values)
print('total gen nonslack', net.gen.p_mw.sum()+net.sgen.p_mw.sum(), 'total load', net.load.p_mw.sum(), 'slack should', Bg*197/Ptot)
