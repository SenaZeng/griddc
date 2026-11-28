import pandapower as pp
import numpy as np, pandas as pd

net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
limits = pd.read_csv('limits.csv')
lp = pd.read_csv('load_profile.csv')
net.gen.drop(net.gen.index, inplace=True)
net.sgen.drop(net.sgen.index, inplace=True)
for _, row in gens.iterrows():
    pp.create_sgen(net, bus=int(row.bus), p_mw=0.0, name=str(row.gen_id), max_p_mw=float(row.p_max_mw), min_p_mw=0.0)
loads = net.load.p_mw.copy(); net.load.p_mw=0.0
n_bus=net.bus.shape[0]
n_line=net.line.shape[0]; n_trafo=net.trafo.shape[0]
PTDF_line=np.zeros((n_line,n_bus)); PTDF_trafo=np.zeros((n_trafo,n_bus))
for i in range(n_bus):
    idx=pp.create_sgen(net,bus=i,p_mw=1.0,name='tmp')
    pp.rundcpp(net, calculate_voltage_angles=True, init='flat')  # default trafo_model='t'
    PTDF_line[:,i]=net.res_line.p_from_mw.values
    PTDF_trafo[:,i]=net.res_trafo.p_hv_mw.values
    net.sgen.drop(idx,inplace=True)
net.load.p_mw=loads
L0=float(net.load.p_mw.sum()); S=float(gens.p_max_mw.sum())
Gbus=np.zeros(n_bus); Lbus=np.zeros(n_bus)
for _,row in gens.iterrows(): Gbus[int(row.bus)]+=float(row.p_max_mw)
for _,row in net.load.iterrows(): Lbus[int(row.bus)]+=float(row.p_mw)
e6=np.zeros(n_bus); e6[6]=1
vec_h=(L0/S)*Gbus - Lbus; vec_q=(1/S)*Gbus - e6
C=np.concatenate([PTDF_line@vec_h, PTDF_trafo@vec_h])
D=np.concatenate([PTDF_line@vec_q, PTDF_trafo@vec_q])
normal=limits.normal_mw.values.astype(float)
h=lp.h.values
# rigid
upper=np.full(len(h), np.inf)
for k in range(len(C)):
    dd=D[k]
    if dd>1e-12: ub=(normal[k]-C[k]*h)/dd
    elif dd<-1e-12: ub=(-normal[k]-C[k]*h)/dd
    else: continue
    upper=np.minimum(upper, ub)
upper=np.minimum(upper, S-h*L0)
Prigid=upper.min()
print('default rigid', Prigid)
# UB bounds for LP
UB=np.full(len(h), np.inf); LB=np.full(len(h), -np.inf)
for k in range(len(C)):
    dd=D[k]
    if abs(dd)<1e-12: continue
    if dd>0:
        lb=(-normal[k]-C[k]*h)/dd; ub=(normal[k]-C[k]*h)/dd
    else:
        lb=(normal[k]-C[k]*h)/dd; ub=(-normal[k]-C[k]*h)/dd
    LB=np.maximum(LB,lb); UB=np.minimum(UB,ub)
UB=np.minimum(UB, S-h*L0)
LB=np.maximum(LB,0)
print('UB min default', UB.min(), 'UB max', UB.max(), 'LB max', LB.max())
print('diff UB vs saved', np.max(np.abs(UB - np.load('interval_bounds.npz')['UB'])))
