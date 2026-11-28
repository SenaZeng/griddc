import pandapower as pp, numpy as np, pandas as pd
from pandapower.pypower.makePTDF import makePTDF
net=pp.from_json('network.json')
pp.runpp(net)
ppci=net._ppc
H=makePTDF(ppci, slack=ppci['bus'][ppci['bus'][:,1]==3,0].astype(int))
print(H.shape)
branches=ppci['branch']
# test: assign dispatch per rule A
gens=pd.read_csv('generators.csv')
Pmax_tot=gens.p_max_mw.sum(); print('Pmax_tot',Pmax_tot)
Ltot=net.load.p_mw.sum(); print('Ltot',Ltot)
h=1.0; P=50.0
S=h*Ltot+P
alpha=gens.groupby('bus').p_max_mw.sum()/Pmax_tot
alpha=alpha.reindex(range(len(net.bus)),fill_value=0.0).values
Pbus=S*alpha - net.load.p_mw.reindex(range(len(net.bus)),fill_value=0.0).values
Pbus[0]-=P  # DC load at bus0
print('sum Pbus',Pbus.sum())
flows=H@Pbus
# rundcpp
net2=pp.from_json('network.json')
for i,row in gens.iterrows():
    pass
# set: gens table
net2.load.p_mw=net2.load.p_mw*h
net2.load.loc[net2.load.bus==0,'p_mw']+=P
# generator outputs
net2.gen.p_mw = [row.p_max_mw*S/Pmax_tot for _,row in pd.read_csv('generators.csv').iloc[:10].iterrows()]
sg=pd.read_csv('generators.csv').iloc[10:32]
net2.sgen.p_mw = list(sg.p_max_mw*S/Pmax_tot)
net2.ext_grid['p_mw']=197.0*S/Pmax_tot
pp.rundcpp(net2)
fl2=np.concatenate([net2.res_line.p_from_mw.values, net2.res_trafo.p_hv_mw.values])
print(np.max(np.abs(flows-fl2)))
for i in range(38):
    print(i, round(flows[i],4), round(fl2[i],4))
