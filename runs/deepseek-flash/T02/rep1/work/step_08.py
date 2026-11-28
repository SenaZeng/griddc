import numpy as np, pandas as pd, pandapower as pp, copy
H=np.load('H.npy'); gens=pd.read_csv('generators.csv'); limits=pd.read_csv('limits.csv')
net=pp.from_json('network.json'); bidx={i:i for i in range(24)}
load_bus=np.zeros(24)
for _,r in net.load.iterrows(): load_bus[r.bus]+=r.p_mw
nu=len(gens)
x={ 'gen_0': 20.0, 'gen_1': 20.0, 'gen_2': 83.7185, 'gen_3': 0.0, 'gen_4': 12.0, 'gen_5': 155.0, 'gen_6': 400.0, 'gen_7': 400.0, 'gen_8': 50.0, 'gen_9': 155.0, 'sgen_0': 20.0, 'sgen_1': 76.0, 'sgen_2': 76.0, 'sgen_3': 20.0, 'sgen_4': 76.0, 'sgen_5': 76.0, 'sgen_6': 100.0, 'sgen_7': 100.0, 'sgen_8': 197.0, 'sgen_9': 197.0, 'sgen_10': 12.0, 'sgen_11': 12.0, 'sgen_12': 12.0, 'sgen_13': 12.0, 'sgen_14': 155.0, 'sgen_15': 50.0, 'sgen_16': 50.0, 'sgen_17': 50.0, 'sgen_18': 50.0, 'sgen_19': 50.0, 'sgen_20': 155.0, 'sgen_21': 350.0, 'ext_grid_0': 197.0}
print('sum pmax', gens.p_max_mw.sum(), 'sum p', sum(x.values()), 'needed', load_bus.sum())
dc = sum(x.values()) - load_bus.sum()
print('dc implied', dc)
# full rundcpp verification
n=copy.deepcopy(net)
n.load['p_mw']=0.0; n.load['q_mvar']=0.0
n.gen['p_mw']=0.0; n.sgen['p_mw']=0.0; n.sgen['q_mvar']=0.0
n.ext_grid['p_mw']=0.0
loads=net.load.copy()
n.load = net.load.copy()
for i,(_,r) in enumerate(n.gen.iterrows()):
    n.gen.loc[i,'p_mw']=x[f'gen_{i}']
for i,(_,r) in enumerate(n.sgen.iterrows()):
    n.sgen.loc[i,'p_mw']=x[f'sgen_{i}']
n.ext_grid.loc[0,'p_mw']=x['ext_grid_0']
n.load.loc[len(n.load)]=dict(name=None,bus=8,p_mw=dc,q_mvar=0.0,const_z_percent=0,const_i_percent=0,scaling=1.0,in_service=True,type=None,controllable=False)
pp.rundcpp(n)
f=np.concatenate([n.res_line.p_from_mw.values,n.res_trafo.p_hv_mw.values])
lim=limits.normal_mw.values
slack=(lim-np.abs(f))
order=np.argsort(slack)
print('min margins:')
for k in order[:6]:
    print(limits.branch_id[k], f[k], lim[k], slack[k])
print('ext_grid res', n.res_ext_grid.p_mw.values, 'max viol', slack.min())
