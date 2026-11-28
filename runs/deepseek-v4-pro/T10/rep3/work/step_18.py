import pandapower as pp
import numpy as np
import pandas as pd

net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
net.gen.drop(net.gen.index, inplace=True)
net.sgen.drop(net.sgen.index, inplace=True)
for _, row in gens.iterrows():
    pp.create_sgen(net, bus=int(row.bus), p_mw=0.0, name=str(row.gen_id), max_p_mw=float(row.p_max_mw), min_p_mw=0.0)
loads = net.load.p_mw.copy()
net.load.p_mw=0.0
n_bus=net.bus.shape[0]
n_line=net.line.shape[0]; n_trafo=net.trafo.shape[0]
PTDF_line_pi=np.zeros((n_line,n_bus)); PTDF_trafo_pi=np.zeros((n_trafo,n_bus))
for i in range(n_bus):
    idx=pp.create_sgen(net,bus=i,p_mw=1.0,name='tmp')
    pp.rundcpp(net, trafo_model='pi', calculate_voltage_angles=True, init='flat')
    PTDF_line_pi[:,i]=net.res_line.p_from_mw.values
    PTDF_trafo_pi[:,i]=net.res_trafo.p_hv_mw.values
    net.sgen.drop(idx,inplace=True)
# default 't'
net.load.p_mw=0.0
PTDF_line_t=np.zeros((n_line,n_bus)); PTDF_trafo_t=np.zeros((n_trafo,n_bus))
for i in range(n_bus):
    idx=pp.create_sgen(net,bus=i,p_mw=1.0,name='tmp')
    pp.rundcpp(net, calculate_voltage_angles=True, init='flat')  # default
    PTDF_line_t[:,i]=net.res_line.p_from_mw.values
    PTDF_trafo_t[:,i]=net.res_trafo.p_hv_mw.values
    net.sgen.drop(idx,inplace=True)
print('line PTDF diff max', np.max(np.abs(PTDF_line_pi-PTDF_line_t)))
print('trafo PTDF diff max', np.max(np.abs(PTDF_trafo_pi-PTDF_trafo_t)))
print('line first pi', PTDF_line_pi[0,:5])
print('line first t', PTDF_line_t[0,:5])
print('trafo pi row0', PTDF_trafo_pi[0,:8])
print('trafo t row0', PTDF_trafo_t[0,:8])
