import pandapower as pp, pandas as pd, numpy as np

net=pp.from_json('network.json')
# Clean net for PTDF: zero all injections except ext_grid slack
net2=pp.create_empty_network()
# easier deep copy then zero
import copy
net2=copy.deepcopy(net)
net2.load['p_mw']=0.0
net2.load['q_mvar']=0.0
net2.sgen['p_mw']=0.0
net2.sgen['q_mvar']=0.0
net2.gen['p_mw']=0.0
net2.gen['vm_pu']=1.0
# ext_grid remains at bus 12 with vm_pu.
buses=net2.bus.index.tolist()
n=len(buses)
# build branch list as line_0..line_32, trafo_0..trafo_4
def run_flow(net):
    pp.rundcpp(net, trafo_model='pi', check_connectivity=False, init='flat')
    # maybe returns
    return net.res_line.p_from_mw.values.copy(), net.res_trafo.p_hv_mw.values.copy()

base_l, base_t = run_flow(net2)
print('base line', base_l[:5], base_l.max(), 'trafo', base_t)
PTDF_l=np.zeros((len(net2.line), n))
PTDF_t=np.zeros((len(net2.trafo), n))
for idx,b in enumerate(buses):
    nt=copy.deepcopy(net2)
    # add load at bus b of 1 MW
    pp.create_load(nt, b, p_mw=1.0, q_mvar=0.0)
    l,t=run_flow(nt)
    PTDF_l[:,idx]=l
    PTDF_t[:,idx]=t
print('PTDF_l shape', PTDF_l.shape)
print('PTDF_l first col', PTDF_l[:,0])
print('PTDF_t', PTDF_t)
# save
np.save('PTDF_l.npy', PTDF_l)
np.save('PTDF_t.npy', PTDF_t)
