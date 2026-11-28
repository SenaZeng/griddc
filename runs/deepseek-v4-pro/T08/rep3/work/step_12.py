import pandapower as pp, numpy as np, pandas as pd
from pandapower.pypower.makeBdc import makeBdc
from pandapower.pypower.idx_bus import BUS_TYPE, BUS_I

net = pp.from_json('network.json')
ppc0 = pp.converter.to_ppc(net, calculate_voltage_angles=False, init='flat')
bus0 = ppc0['bus']; branch0=ppc0['branch']
Bbus,Bf,Pbusinj,Pfinj,Cft=makeBdc(bus0,branch0)
nb=bus0.shape[0]; nl=branch0.shape[0]
slack=int(np.where(bus0[:,BUS_TYPE]==3)[0][0])
ns=[i for i in range(nb) if i!=slack]
Binv=np.linalg.inv(Bbus[np.ix_(ns,ns)].toarray())
PTDF=np.zeros((nl,nb)); PTDF[:,ns]=Bf[:,ns].toarray()@Binv

units=pd.read_csv('generators.csv')
pmax_by_bus=np.zeros(nb)
for b,v in units.groupby('bus')['p_max_mw'].sum().items(): pmax_by_bus[int(b)]=v
bg=np.zeros(nb)
for _,row in net.load.iterrows(): bg[int(row['bus'])] += row['p_mw']
Pmax_total=pmax_by_bus.sum(); B_total=bg.sum(); e22=np.zeros(nb); e22[22]=1
a_bg=PTDF@(pmax_by_bus*B_total/Pmax_total-bg)
a_dc=PTDF@(pmax_by_bus/Pmax_total-e22)

h=0.95; P=100.0
D=P
injections = pmax_by_bus*(B_total*h+D)/Pmax_total - bg*h - e22*D
print('injection sum', injections.sum())

# create net copy and zero things
n2 = pp.from_json('network.json')
n2.load['p_mw']=0.0
n2.load['q_mvar']=0.0
# zero original gen and sgen
n2.gen['p_mw']=0.0
n2.sgen['p_mw']=0.0
n2.ext_grid['p_mw']=0.0
n2.ext_grid['min_p_mw']=-9999.0
n2.ext_grid['max_p_mw']=9999.0
# add sgen at each bus with net injection (negative consumption)
for b in range(nb):
    if abs(injections[b])>1e-12:
        pp.create_sgen(n2, b, p_mw=float(injections[b]), q_mvar=0.0, name='inj%d'%b)
try:
    pp.rundcpp(n2, trafo_model='pi', init='flat')
    print('rundcpp converged')
    flows_pp = np.concatenate([n2.res_line.p_from_mw.values, n2.res_trafo.p_hv_mw.values])
    flows_ptdf = PTDF @ injections
    print('max diff', np.max(np.abs(flows_pp-flows_ptdf)))
    print('flows_pp first', flows_pp[:5])
    print('flows_ptdf first', flows_ptdf[:5])
    print('res ext_grid p', n2.res_ext_grid)
except Exception as e:
    import traceback; traceback.print_exc()
