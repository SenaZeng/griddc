import numpy as np, pandas as pd, pandapower as pp
lim=pd.read_csv('limits.csv'); net=pp.from_json('network.json'); pp.rundcpp(net)
br=net['_ppc']['internal']['branch']
nl=br.shape[0]
for r in lim.itertuples():
    idx=int(r.branch_id.split('_')[1]); f,t=int(br[idx,0]),int(br[idx,1])
    if not(f==r.from_bus and t==r.to_bus):
        print(r.branch_id, r.from_bus,r.to_bus,'ppc:',f,t)