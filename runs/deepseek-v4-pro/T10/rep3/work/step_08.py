import pandapower as pp
import numpy as np
import pandas as pd

net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
net.gen.drop(net.gen.index, inplace=True)
net.sgen.drop(net.sgen.index, inplace=True)
for _, row in gens.iterrows():
    pp.create_sgen(net, bus=int(row.bus), p_mw=0.0, name=str(row.gen_id), max_p_mw=float(row.p_max_mw), min_p_mw=0.0)
# store original loads
loads = net.load.p_mw.copy()
net.load.p_mw = 0.0

n_bus = net.bus.shape[0]
n_line = net.line.shape[0]
n_trafo = net.trafo.shape[0]
PTDF_line = np.zeros((n_line, n_bus))
PTDF_trafo = np.zeros((n_trafo, n_bus))

for i in range(n_bus):
    # create temp sgen at bus i p=1
    idx = pp.create_sgen(net, bus=i, p_mw=1.0, name='tmp')
    try:
        pp.rundcpp(net, trafo_model='pi', calculate_voltage_angles=True, init='flat')
    except Exception as e:
        print('error bus', i, e)
        raise
    PTDF_line[:, i] = net.res_line.p_from_mw.values
    PTDF_trafo[:, i] = net.res_trafo.p_hv_mw.values
    net.sgen.drop(idx, inplace=True)

# restore loads
net.load.p_mw = loads
print('PTDF line shape', PTDF_line.shape)
print('PTDF trafo shape', PTDF_trafo.shape)
print('line PTDF first 5 rows, buses 0..')
print(PTDF_line[:5])
print('trafo PTDF')
print(PTDF_trafo)

# Verify with h=1, P=0 using PTDF
L0 = net.load.p_mw.sum()
S = gens.p_max_mw.sum()
Gbus = np.zeros(n_bus)
Lbus = np.zeros(n_bus)
for _, row in gens.iterrows():
    Gbus[int(row.bus)] += row.p_max_mw
for _, row in net.load.iterrows():
    Lbus[int(row.bus)] += row.p_mw
alpha = L0/S
p = alpha*Gbus - Lbus  # full net injection, sum zero
flow_line = PTDF_line @ p
flow_trafo = PTDF_trafo @ p
print('sum p', p.sum())
print('flow line first', flow_line[:10])
# Now run actual at h=1 p=0
for j, row in gens.iterrows():
    idx = net.sgen[net.sgen.name==str(row.gen_id)].index[0]
    net.sgen.at[idx,'p_mw'] = float(row.p_max_mw)*alpha
pp.rundcpp(net, trafo_model='pi', calculate_voltage_angles=True, init='flat')
print('actual line first', net.res_line.p_from_mw.values[:10])
print('diff max line', np.max(np.abs(flow_line - net.res_line.p_from_mw.values)))
print('diff max trafo', np.max(np.abs(flow_trafo - net.res_trafo.p_hv_mw.values)))
