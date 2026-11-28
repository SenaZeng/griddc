import pandapower as pp, numpy as np, pandas as pd, json
# Recompute and validate optimum with actual pandapower DC.
net = pp.from_json('network.json')
ppc = pp.converter.to_ppc(net, calculate_voltage_angles=False, init='flat')
from pandapower.pypower.makeBdc import makeBdc
from pandapower.pypower.idx_bus import BUS_TYPE
bus=ppc['bus']; branch=ppc['branch']
Bbus,Bf,Pbusinj,Pfinj,Cft=makeBdc(bus,branch)
nb=bus.shape[0]; nl=branch.shape[0]
slack=int(np.where(bus[:,BUS_TYPE]==3)[0][0])
ns=[i for i in range(nb) if i!=slack]
Binv=np.linalg.inv(Bbus[np.ix_(ns,ns)].toarray())
PTDF=np.zeros((nl,nb)); PTDF[:,ns]=Bf[:,ns].toarray()@Binv
units=pd.read_csv('generators.csv')
pmax_by_bus=np.zeros(nb)
for b,v in units.groupby('bus')['p_max_mw'].sum().items(): pmax_by_bus[int(b)]=v
Pmax_total=pmax_by_bus.sum()
bg=np.zeros(nb)
for _,row in net.load.iterrows(): bg[int(row['bus'])] += row['p_mw']
B_total=bg.sum(); e22=np.zeros(nb); e22[22]=1
a_bg=PTDF@(pmax_by_bus*B_total/Pmax_total-bg)
a_dc=PTDF@(pmax_by_bus/Pmax_total-e22)
limits=pd.read_csv('limits.csv'); normal=limits['normal_mw'].values.astype(float)
h=pd.read_csv('load_profile.csv')['h'].values.astype(float)
T=24

P=103.09577864583204
d=np.array([0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,11.2196599,25.31890365,25.31890365,0,0,0,0,0])
r=np.array([0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,15.4643668,15.4643668,15.4643668,15.4643668,0])
# Use LP solution exactly by re-running? For validation approximate okay.

max_viol=0; max_branch=None
max_flow_info=[]
for t in range(T):
    D=P-d[t]+r[t]
    inj=pmax_by_bus*(B_total*h[t]+D)/Pmax_total - bg*h[t] - e22*D
    # run pandapower
    n2=pp.from_json('network.json')
    n2.load['p_mw']=0; n2.load['q_mvar']=0
    n2.gen['p_mw']=0; n2.sgen['p_mw']=0; n2.ext_grid['p_mw']=0
    n2.ext_grid['min_p_mw']=-9999; n2.ext_grid['max_p_mw']=9999
    for b in range(nb):
        if abs(inj[b])>1e-12:
            pp.create_sgen(n2,b,p_mw=float(inj[b]),q_mvar=0)
    pp.rundcpp(n2, trafo_model='pi', init='flat')
    flows=np.concatenate([n2.res_line.p_from_mw.values,n2.res_trafo.p_hv_mw.values])
    viol=np.abs(flows)-normal
    if viol.max()>max_viol:
        max_viol=viol.max(); max_branch=(t,np.argmax(viol),flows[np.argmax(viol)],normal[np.argmax(viol)])
    if viol.max()>1e-7:
        print('VIOL t',t+1,'branch',np.argmax(viol),viol.max())
print('max_viol',max_viol,'max_branch',max_branch)
# print binding branches in LP model
for t in range(T):
    D=P-d[t]+r[t]
    flows=a_bg*h[t]+a_dc*D
    close=np.where(np.abs(np.abs(flows)-normal)<1e-6)[0]
    if len(close):
        print('binding t',t+1, [(int(k),limits.branch_id[k], flows[k]) for k in close])
