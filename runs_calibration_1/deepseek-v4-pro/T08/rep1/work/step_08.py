import pandapower as pp
import pandas as pd
import numpy as np

def build_and_run(h, p_dc):
    net=pp.from_json('network.json')
    gens=pd.read_csv('generators.csv')
    sum_max=gens.p_max_mw.sum()
    total_load=h*net.load.p_mw.sum() + p_dc
    net.gen.drop(net.gen.index, inplace=True)
    net.sgen.drop(net.sgen.index, inplace=True)
    for _, row in gens.iterrows():
        pp.create_sgen(net, row.bus, p_mw=row.p_max_mw/sum_max*total_load, name=row.gen_id, in_service=True)
    net.load['p_mw'] = net.load['p_mw'] * h
    if p_dc != 0:
        pp.create_load(net, 22, p_mw=p_dc, name='dc')
    pp.rundcpp(net)
    line_flows = net.res_line.p_from_mw.values.copy()
    trafo_flows = net.res_trafo.p_hv_mw.values.copy()
    return line_flows, trafo_flows

A_line, A_trafo = build_and_run(1.0, 0.0)
B_line, B_trafo = build_and_run(0.0, 1.0)
np.save('A_line.npy', A_line)
np.save('A_trafo.npy', A_trafo)
np.save('B_line.npy', B_line)
np.save('B_trafo.npy', B_trafo)
print('A_line', A_line)
print('B_line', B_line)
print('A_trafo', A_trafo)
print('B_trafo', B_trafo)
print('shapes', A_line.shape, A_trafo.shape)
