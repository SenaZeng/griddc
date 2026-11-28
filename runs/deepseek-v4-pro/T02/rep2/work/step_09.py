import pandapower as pp
import numpy as np, json

net=pp.from_json('network.json')
net.load['p_mw']=0
net.sgen['p_mw']=0
net.gen['p_mw']=0
slack_bus=int(net.ext_grid.loc[0,'bus'])
non_slack=[b for b in net.bus.index if b!=slack_bus]

def flows(net):
    pp.rundcpp(net)  # default trafo_model='t'
    return np.concatenate([net.res_line['p_from_mw'].values, net.res_trafo['p_hv_mw'].values])

f0=flows(net)
print('base sum', f0.sum())
K=np.zeros((len(f0), len(non_slack)))
for j,b in enumerate(non_slack):
    net2=net.deepcopy()
    pp.create_sgen(net2, b, p_mw=1.0, q_mvar=0)
    K[:,j]=flows(net2)-f0
np.save('K_t.npy', K)
print('shape', K.shape)
print('first col line flows', K[:15,0])
