import pandapower as pp
import numpy as np
import pandas as pd
import json

net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
limits = pd.read_csv('limits.csv')
lp = pd.read_csv('load_profile.csv')
net.gen.drop(net.gen.index, inplace=True)
net.sgen.drop(net.sgen.index, inplace=True)
for _, row in gens.iterrows():
    pp.create_sgen(net, bus=int(row.bus), p_mw=0.0, name=str(row.gen_id), max_p_mw=float(row.p_max_mw), min_p_mw=0.0)

loads = net.load.p_mw.copy()
net.load.p_mw = 0.0
n_bus = net.bus.shape[0]
n_line = net.line.shape[0]
n_trafo = net.trafo.shape[0]
PTDF_line = np.zeros((n_line, n_bus))
PTDF_trafo = np.zeros((n_trafo, n_bus))
for i in range(n_bus):
    idx = pp.create_sgen(net, bus=i, p_mw=1.0, name='tmp')
    pp.rundcpp(net, trafo_model='pi', calculate_voltage_angles=True, init='flat')
    PTDF_line[:, i] = net.res_line.p_from_mw.values
    PTDF_trafo[:, i] = net.res_trafo.p_hv_mw.values
    net.sgen.drop(idx, inplace=True)
net.load.p_mw = loads

L0 = float(net.load.p_mw.sum())
S = float(gens.p_max_mw.sum())
Gbus = np.zeros(n_bus)
Lbus = np.zeros(n_bus)
for _, row in gens.iterrows():
    Gbus[int(row.bus)] += float(row.p_max_mw)
for _, row in net.load.iterrows():
    Lbus[int(row.bus)] += float(row.p_mw)
e6 = np.zeros(n_bus); e6[6]=1.0
vec_h = (L0/S)*Gbus - Lbus
vec_q = (1.0/S)*Gbus - e6
C_line = PTDF_line @ vec_h
D_line = PTDF_line @ vec_q
C_trafo = PTDF_trafo @ vec_h
D_trafo = PTDF_trafo @ vec_q
# combine in limits order
# need map branch_id to order. limits is 38 rows, probably line_0..32 then trafo_0..4
print(limits.branch_id.head(35).tolist())
print(limits.branch_id.tail(10).tolist())
C = np.concatenate([C_line, C_trafo])
D = np.concatenate([D_line, D_trafo])
normal = limits.normal_mw.values.astype(float)
print('shapes', C.shape, D.shape, normal.shape)
print('C first 10', C[:10])
print('D first 10', D[:10])
print('normal first', normal[:10])
# Verify a random h,q with actual pandapower
np.random.seed(0)
h=0.73; q=50.0
alpha=(h*L0+q)/S
# set sgen
for j, row in gens.iterrows():
    idx = net.sgen[net.sgen.name==str(row.gen_id)].index[0]
    net.sgen.at[idx,'p_mw'] = float(row.p_max_mw)*alpha
net.load.p_mw = h*loads
# add data center load at bus6 q
# original net has load at bus6? yes include; add extra load? We can create temp load at bus6 q, but q is net data center power, separate.
pp.create_load(net, bus=6, p_mw=q, name='dc')
pp.rundcpp(net, trafo_model='pi', calculate_voltage_angles=True, init='flat')
flow_actual = np.concatenate([net.res_line.p_from_mw.values, net.res_trafo.p_hv_mw.values])
flow_pred = C*h + D*q
print('verify max diff', np.max(np.abs(flow_actual-flow_pred)))
print('flow_pred first', flow_pred[:10])
print('flow_actual first', flow_actual[:10])
# save coefficients
np.savez('coeffs.npz', C=C, D=D, normal=normal, L0=L0, S=S, h=lp.h.values)
print('saved')
