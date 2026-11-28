import pandapower as pp, pandas as pd, numpy as np, warnings
warnings.filterwarnings('ignore')
gens=pd.read_csv('generators.csv'); Pmax_sum=gens.p_max_mw.sum()
x=257.41025
# Model A: added gen at bus12, total gen = load, slack ~0
net=pp.from_json('network.json')
total_load=net.load.p_mw.sum()+x
factor=total_load/Pmax_sum
for i in range(10): net.gen.at[i,'p_mw']=gens.loc[i,'p_max_mw']*factor
for i in range(22): net.sgen.at[i,'p_mw']=gens.loc[10+i,'p_max_mw']*factor; net.sgen.at[i,'q_mvar']=0
pp.create_gen(net,bus=12,p_mw=gens.loc[32,'p_max_mw']*factor,min_p_mw=0,max_p_mw=197,name='ext_as_gen',vm_pu=net.ext_grid.vm_pu.iloc[0])
pp.create_load(net,bus=13,p_mw=x,q_mvar=0,name='dc')
pp.rundcpp(net, trafo_model='t')
print('Model A line9', net.res_line.p_from_mw[9], 'slack', net.res_ext_grid.p_mw.values, 'total gen', net.gen.p_mw.sum()+net.sgen.p_mw.sum())

# Model B: no added gen, non-ext generation, slack = ext share
net2=pp.from_json('network.json')
total_load=net2.load.p_mw.sum()+x
factor=total_load/Pmax_sum
for i in range(10): net2.gen.at[i,'p_mw']=gens.loc[i,'p_max_mw']*factor
for i in range(22): net2.sgen.at[i,'p_mw']=gens.loc[10+i,'p_max_mw']*factor; net2.sgen.at[i,'q_mvar']=0
pp.create_load(net2,bus=13,p_mw=x,q_mvar=0,name='dc')
pp.rundcpp(net2, trafo_model='t')
print('Model B line9', net2.res_line.p_from_mw[9], 'slack', net2.res_ext_grid.p_mw.values, 'total gen', net2.gen.p_mw.sum()+net2.sgen.p_mw.sum())
print('line17 A', net.res_line.p_from_mw[17], 'B', net2.res_line.p_from_mw[17])
print('max ext share should', gens.loc[32,'p_max_mw']*factor)
