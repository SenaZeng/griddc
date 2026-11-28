import pandapower as pp
import pandas as pd, numpy as np

net=pp.from_json('network.json')
# zero loads and generators to compute sensitivity
net.load['p_mw']=0
net.sgen['p_mw']=0
net.gen['p_mw']=0
# ext_grid remains slack. Do we set ext_grid p_mw? rundcpp resets.
slack_bus = int(net.ext_grid.loc[0,'bus'])
print('slack', slack_bus)
nbus=len(net.bus)
non_slack=[b for b in net.bus.index if b!=slack_bus]

def flows_from_net(net):
    pp.rundcpp(net, trafo_model='pi', init='flat', check_connectivity=False)
    line_f = net.res_line['p_from_mw'].values.copy()
    trafo_f = net.res_trafo['p_hv_mw'].values.copy()
    return np.concatenate([line_f, trafo_f])

# base zero flows
f0=flows_from_net(net)
print('base', f0[:5], f0.sum())

K=np.zeros((len(f0), len(non_slack)))
for j,b in enumerate(non_slack):
    net2=net.deepcopy() # may be heavy but ok
    pp.create_sgen(net2, b, p_mw=1.0, q_mvar=0, name='pert')
    f=flows_from_net(net2)
    K[:,j]=f-f0
    if j<3: print('col',b, f[:10])
np.save('K.npy', K)
# also save index mapping
with open('mapping.json','w') as fp:
    import json
    json.dump({'slack_bus':slack_bus,'non_slack':non_slack}, fp)
print('K shape', K.shape)
print('K columns sum?', K.sum(axis=0)[:5])
print('first 10 cols norm')
print(np.linalg.norm(K[:,:10],axis=0))
