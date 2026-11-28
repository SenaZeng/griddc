import pandapower as pp, numpy as np
net=pp.from_json('network.json')
net.line.loc[0,'in_service']=False
pp.rundcpp(net, check_connectivity=False)
br=net._ppc['branch']
ids=[]
for i in net.line.index:
    if net.line.at[i,'in_service']: ids.append(f'line_{i}')
for i in net.trafo.index:
    if net.trafo.at[i,'in_service']: ids.append(f'trafo_{i}')
print('ppc rows', br.shape[0], 'ids len', len(ids))
for r in range(min(br.shape[0], len(ids))):
    print(r, ids[r], int(br[r,0]), int(br[r,1]))
