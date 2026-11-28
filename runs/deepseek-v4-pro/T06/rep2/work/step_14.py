import pandapower as pp, pandas as pd, numpy as np, warnings
warnings.filterwarnings('ignore')
gens=pd.read_csv('generators.csv'); Pmax_sum=gens.p_max_mw.sum()
limits=pd.read_csv('limits.csv')
limits.loc[limits.branch_id=='line_17','normal_mw']=460.121
limits.loc[limits.branch_id=='line_17','emergency_mw']=552.145

def prep(x):
    net=pp.from_json('network.json')
    factor=(net.load.p_mw.sum()+x)/Pmax_sum
    for i in range(10): net.gen.at[i,'p_mw']=gens.loc[i,'p_max_mw']*factor
    for i in range(22):
        net.sgen.at[i,'p_mw']=gens.loc[10+i,'p_max_mw']*factor
        net.sgen.at[i,'q_mvar']=0.0
    pp.create_gen(net,bus=12,p_mw=gens.loc[32,'p_max_mw']*factor,min_p_mw=0,max_p_mw=197,name='ext_as_gen',vm_pu=net.ext_grid.vm_pu.iloc[0])
    pp.create_load(net,bus=13,p_mw=x,q_mvar=0,name='dc')
    pp.rundcpp(net, trafo_model='t')
    return net.res_line.p_from_mw.values.copy()

x0=0.0; x1=300.0
f0=prep(x0)[9]; f1=prep(x1)[9]
print('f0',f0,'f1',f1,'slope',(f1-f0)/(x1-x0))
limit=limits.loc[limits.branch_id=='line_9','normal_mw'].values[0]
print('limit',limit)
x_exact=(limit-f0)*(x1-x0)/(f1-f0)
print('x_exact',x_exact)
# compute flow at exact
net=pp.from_json('network.json')
factor=(net.load.p_mw.sum()+x_exact)/Pmax_sum
for i in range(10): net.gen.at[i,'p_mw']=gens.loc[i,'p_max_mw']*factor
for i in range(22):
    net.sgen.at[i,'p_mw']=gens.loc[10+i,'p_max_mw']*factor
    net.sgen.at[i,'q_mvar']=0.0
pp.create_gen(net,bus=12,p_mw=gens.loc[32,'p_max_mw']*factor,min_p_mw=0,max_p_mw=197,name='ext_as_gen',vm_pu=net.ext_grid.vm_pu.iloc[0])
pp.create_load(net,bus=13,p_mw=x_exact,q_mvar=0,name='dc')
pp.rundcpp(net, trafo_model='t')
print('flow at exact line9', net.res_line.p_from_mw[9])
print('line17', net.res_line.p_from_mw[17], limits.loc[limits.branch_id=='line_17','normal_mw'].values[0])
