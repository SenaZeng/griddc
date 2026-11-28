import pandapower as pp, numpy as np, pandas as pd, json, networkx as nx, time

def build_base():
    net = pp.from_json('network.json')
    for b in range(len(net.bus)):
        pp.create_sgen(net, b, p_mw=0.0, q_mvar=0.0, name=f'aux{b}')
    aux_sgen = list(net.sgen.index[-len(net.bus):])
    pp.create_load(net, 12, p_mw=1.0, q_mvar=0.0, name='auxslack')
    aux_load = net.load.index[-1]
    net.load['p_mw'] = 0.0; net.load.loc[aux_load,'p_mw']=1.0
    net.gen['p_mw']=0.0
    net.sgen['p_mw']=0.0
    return net, aux_sgen, aux_load

net, aux_sgen, aux_load = build_base()
t0=time.time()
pp.rundcpp(net)
print('one dcpf time', time.time()-t0)
fl = np.concatenate([net.res_line.p_mw.values, net.res_trafo.p_mw.values])
print(fl.shape, np.abs(fl).max())
print(net.res_line.columns.tolist())
