import pandapower as pp, pandas as pd, numpy as np
import copy

net = pp.from_json('network.json')
slack_bus = int(net.ext_grid.bus.iloc[0])
buses = net.bus.index.tolist()
n_branch = len(net.line) + len(net.trafo)
print('slack', slack_bus, 'buses', buses, 'n_branch', n_branch)

def make_zero_net():
    n = copy.deepcopy(net)
    n.load['p_mw'] = 0.0
    n.load['q_mvar'] = 0.0
    n.gen['p_mw'] = 0.0
    n.sgen['p_mw'] = 0.0
    n.sgen['q_mvar'] = 0.0
    return n

def run_dc(n):
    pp.rundcpp(n, trafo_model='pi')
    return n

ptdf = np.zeros((n_branch, len(buses)))
for bus in buses:
    if bus == slack_bus:
        continue
    n = make_zero_net()
    pp.create_sgen(n, bus=bus, p_mw=1.0, q_mvar=0.0, name='ptdf_sgen')
    pp.create_load(n, bus=slack_bus, p_mw=1.0, q_mvar=0.0, name='ptdf_load')
    run_dc(n)
    flows = np.concatenate([n.res_line.p_from_mw.values, n.res_trafo.p_hv_mw.values])
    ptdf[:, bus] = flows
np.save('ptdf.npy', ptdf)
np.save('buses.npy', np.array(buses))
print('saved ptdf')
print('first 5 rows')
print(ptdf[:5])
print('max abs', np.max(np.abs(ptdf)))
# Verify with random injections: ensure total net injection zero. Compare superposition to rundcpp
np.random.seed(0)
P_inj = np.zeros(len(buses))
for idx,b in enumerate(buses):
    if b != slack_bus:
        P_inj[idx] = np.random.uniform(-50,50)
P_inj[buses.index(slack_bus)] = -P_inj.sum()
# build net with injections: use sgen for positive and load for negative at each bus
n=make_zero_net()
for idx,b in enumerate(buses):
    val = P_inj[idx]
    if abs(val)<1e-9: continue
    if val>0:
        pp.create_sgen(n, bus=b, p_mw=val, q_mvar=0.0)
    else:
        pp.create_load(n, bus=b, p_mw=-val, q_mvar=0.0)
run_dc(n)
flows_pp = np.concatenate([n.res_line.p_from_mw.values, n.res_trafo.p_hv_mw.values])
flows_super = ptdf @ P_inj
print('verify max diff', np.max(np.abs(flows_pp-flows_super)))
print('flows_pp first', flows_pp[:5])
print('flows_super first', flows_super[:5])
