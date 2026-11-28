import json, numpy as np, pandas as pd, pandapower as pp
gens=pd.read_csv('generators.csv'); lim=pd.read_csv('limits.csv')
dc=414.74345
p={'gen_0':20.0,'gen_1':20.0,'gen_2':None,'gen_3':0.0,'gen_4':12.0,'gen_5':155.0,'gen_6':400.0,'gen_7':400.0,'gen_8':50.0,'gen_9':155.0,
   'sgen_0':20.0,'sgen_1':76.0,'sgen_2':76.0,'sgen_3':20.0,'sgen_4':76.0,'sgen_5':76.0,'sgen_6':100.0,'sgen_7':100.0,'sgen_8':197.0,'sgen_9':197.0,
   'sgen_10':12.0,'sgen_11':12.0,'sgen_12':12.0,'sgen_13':12.0,'sgen_14':155.0,'sgen_15':50.0,'sgen_16':50.0,'sgen_17':50.0,'sgen_18':50.0,'sgen_19':50.0,
   'sgen_20':155.0,'sgen_21':350.0,'ext_grid_0':197.0}
tot=2973.975
p['gen_2']=round(tot+dc-sum(v for k,v in p.items() if k!='gen_2'),6)
print('gen_2',p['gen_2'], 'sum+', round(sum(p.values()),9), 'need', tot+dc)
net=pp.from_json('network.json')
net.gen['p_mw']=[p[g] for g in gens.gen_id[:10]]
net.sgen['p_mw']=[p[g] for g in gens.gen_id[10:32]]
net.ext_grid['p_mw']=p['ext_grid_0']
pp.create_load(net,8,p_mw=dc)
pp.rundcpp(net)
fl=np.concatenate([net.res_line.p_from_mw.values,net.res_trafo.p_hv_mw.values])
viol = np.abs(fl)-lim.normal_mw.values
print('max viol', viol.max(), lim.branch_id[viol.argmax()])
print('max ratio', (np.abs(fl)/lim.normal_mw.values).max())
print('ext grid res', net.res_ext_grid.p_mw.values)
# ordering of dispatch per csv
disp={gid: round(float(p[gid]),6) for gid in gens.gen_id}
print(len(disp), all(0<=disp[g]<=m+1e-9 for g,m in zip(gens.gen_id,gens.p_max_mw)))
json.dump({'value':round(dc,5),'dispatch':disp}, open('answer.json','w'), indent=1)
print(open('answer.json').read())