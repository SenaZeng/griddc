import pandapower as pp, numpy as np, pandas as pd, pickle
A=pickle.load(open('A.pkl','rb'))
net0=pp.from_json('network.json')
gen = pd.read_csv('generators.csv')
loads = net0.load[['bus','p_mw']].copy()
Ltot0 = loads.p_mw.sum()
Gtot = gen.p_max_mw.sum()
print('Ltot',Ltot0,'Gtot',Gtot)

def injections(h,P,d=0.0,r=0.0):
    Pc = P - d + r
    p = np.zeros(24)
    factor = (h*Ltot0 + Pc)/Gtot
    for _,g in gen.iterrows():
        p[int(g.bus)] += g.p_max_mw*factor
    for _,l in loads.iterrows():
        p[int(l.bus)] -= h*l.p_mw
    p[22] -= Pc
    return p

def direct(h,P):
    net = pp.from_json('network.json')
    net.load['p_mw'] = h*net0.load.p_mw.values
    factor = (h*Ltot0+P)/Gtot
    net.gen['p_mw'] = [gm*factor for gm in net0.gen.max_p_mw.values]
    net.sgen['p_mw'] = [gm*factor for gm in net0.sgen.max_p_mw.values]
    pp.rundcpp(net)
    return np.concatenate([net.res_line.p_from_mw.values, net.res_trafo.p_hv_mw.values]), net.res_ext_grid.p_mw.values

# check net.gen max_p_mw matches csv
print(net0.gen.max_p_mw.values, net0.sgen.max_p_mw.values)
h=1.0; P=100.0
fd, res_ext = direct(h,P)
p = injections(h,P)
fp = A@p
print('max diff', np.abs(fd-fp).max(), 'ext_grid p', res_ext)
