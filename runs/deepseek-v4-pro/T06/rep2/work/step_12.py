import pandapower as pp, pandas as pd, numpy as np, warnings
warnings.filterwarnings('ignore')
net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
Pmax_sum=gens.p_max_mw.sum()
x=257.410260848701
# prepare as before
net.load.p_mw = net.load.p_mw
factor = (net.load.p_mw.sum()+x)/Pmax_sum
for i in range(10):
    net.gen.at[i,'p_mw']=gens.loc[i,'p_max_mw']*factor
for i in range(22):
    net.sgen.at[i,'p_mw']=gens.loc[10+i,'p_max_mw']*factor
    net.sgen.at[i,'q_mvar']=0.0
pp.create_gen(net,bus=12,p_mw=gens.loc[32,'p_max_mw']*factor,min_p_mw=0,max_p_mw=197,name='ext_as_gen',vm_pu=net.ext_grid.vm_pu.iloc[0])
pp.create_load(net,bus=13,p_mw=x,q_mvar=0,name='dc')
pp.rundcpp(net, trafo_model='t')
print('line_9 flow', net.res_line.p_from_mw[9], net.res_line.p_to_mw[9])
print('trafo flows')
print(pd.DataFrame({'hv':net.res_trafo.p_hv_mw,'lv':net.res_trafo.p_lv_mw,'diff':(net.res_trafo.p_hv_mw - net.res_trafo.p_lv_mw)}))
print('line flows around limits')
limits=pd.read_csv('limits.csv')
for i,bid in enumerate([f'line_{i}' for i in range(33)]):
    lim=limits.loc[limits.branch_id==bid,'normal_mw'].values[0]
    flow=abs(net.res_line.p_from_mw[i])
    if lim-flow < 30:
        print(bid,'flow',flow,'lim',lim,'margin',lim-flow)
for j,bid in enumerate([f'trafo_{j}' for j in range(5)]):
    lim=limits.loc[limits.branch_id==bid,'normal_mw'].values[0]
    flow=max(abs(net.res_trafo.p_hv_mw[j]), abs(net.res_trafo.p_lv_mw[j]))
    print(bid,'flow',flow,'lim',lim,'margin',lim-flow)
print('total load', net.load.p_mw.sum(), 'total gen', net.gen.p_mw.sum()+net.sgen.p_mw.sum(), 'slack', net.res_ext_grid.p_mw.sum())
print('sum p at buses?')
