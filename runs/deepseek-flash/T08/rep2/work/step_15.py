import pandapower as pp, numpy as np, pandas as pd, pickle
A=pickle.load(open('A.pkl','rb'))
net0=pp.from_json('network.json'); gen=pd.read_csv('generators.csv')
loads=net0.load[['bus','p_mw']].copy(); Ltot0=loads.p_mw.sum(); Gtot=gen.p_max_mw.sum()
def injections(h,P,d=0.0,r=0.0):
    Pc=P-d+r; p=np.zeros(24); factor=(h*Ltot0+Pc)/Gtot
    for _,g in gen.iterrows(): p[int(g.bus)]+=g.p_max_mw*factor
    for _,l in loads.iterrows(): p[int(l.bus)]-=h*l.p_mw
    p[22]-=Pc
    return p
def direct(h,P):
    net=pp.from_json('network.json')
    net.load['p_mw']=h*net0.load.p_mw.values
    factor=(h*Ltot0+P)/Gtot
    net.gen['p_mw']=[gm*factor for gm in net0.gen.max_p_mw.values]
    net.sgen['p_mw']=[gm*factor for gm in net0.sgen.max_p_mw.values]
    row=net.load.iloc[0].copy(); row['bus']=22; row['p_mw']=P
    net.load.loc[len(net.load)]=row
    pp.rundcpp(net)
    return np.concatenate([net.res_line.p_from_mw.values, net.res_trafo.p_hv_mw.values])
for h,P in [(1.0,100.0),(0.59,300.0),(0.96,50.0)]:
    print(np.abs(direct(h,P)-A@injections(h,P)).max())
