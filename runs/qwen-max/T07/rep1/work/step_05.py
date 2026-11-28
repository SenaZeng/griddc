import pandas as pd, numpy as np, pandapower as pp, json
net = pp.from_json('network.json')
g = pd.read_csv('generators.csv'); lim = pd.read_csv('limits.csv')
hs = pd.read_csv('load_profile.csv')['h'].values
Gtot=g['p_max_mw'].sum(); base=net.load.p_mw.values.copy(); L0=base.sum()
pp.create_load(net,bus=6,p_mw=0.0); dc=net.load.index[-1]
def set_dispatch(total):
    r=total/Gtot
    for _,row in g.iterrows():
        k,i=row.gen_id.rsplit('_',1); i=int(i)
        if k=='gen': net.gen.at[i,'p_mw']=row.p_max_mw*r
        elif k=='sgen': net.sgen.at[i,'p_mw']=row.p_max_mw*r
def flows():
    return np.array([net.res_line.at[int(r.branch_id.split('_')[1]),'p_from_mw'] if r.branch_id.startswith('line')
                     else net.res_trafo.at[int(r.branch_id.split('_')[1]),'p_hv_mw'] for _,r in lim.iterrows()])
P=232.4398792270531
worst=0
for h in hs:
    net.load.p_mw=np.append(base*h,P); set_dispatch(L0*h+P); pp.rundcpp(net)
    util=np.abs(flows())/lim.normal_mw.values
    worst=max(worst,util.max())
print('max utilization at P*:',worst)
# slightly above -> violation
net.load.p_mw=np.append(base*0.48,P+0.01); set_dispatch(L0*0.48+P+0.01); pp.rundcpp(net)
print('util line_9 at P*+0.01, h=0.48:', abs(flows()[9])/lim.normal_mw[9])
json.dump({'value':232.44},open('answer.json','w'))
print(open('answer.json').read())