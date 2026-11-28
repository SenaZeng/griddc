import pandapower as pp, numpy as np, pandas as pd, json, copy
net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
lim = pd.read_csv('limits.csv')
loads = net.load[['bus','p_mw']].copy()
Ltot = loads.p_mw.sum()
pmax = gens.p_max_mw.values
Pmax_tot = pmax.sum()
print('Ltot', Ltot, 'Pmaxtot', Pmax_tot, 'nbus', len(net.bus))

# manual DC model
nbus = len(net.bus)
sn = net.sn_mva
branches = []
for i,row in net.line.iterrows():
    x_ohm = row.x_ohm_per_km*row.length_km
    vn = net.bus.vn_kv.at[row.from_bus]
    x_pu = x_ohm*sn/vn**2/ (row.parallel if row.parallel else 1)
    branches.append(('line_%d'%i, int(row.from_bus), int(row.to_bus), x_pu))
for i,row in net.trafo.iterrows():
    x_pu = row.vk_percent/100*sn/row.sn_mva
    branches.append(('trafo_%d'%i, int(row.hv_bus), int(row.lv_bus), x_pu))
print(len(branches))
for b in branches[:3]+branches[-5:]: print(b)

def solve_flows(pinj, branches, nbus, slack=12):
    B = np.zeros((nbus,nbus))
    for name,f,t,x in branches:
        bb = 1/x
        B[f,f]+=bb; B[t,t]+=bb; B[f,t]-=bb; B[t,f]-=bb
    keep = [i for i in range(nbus) if i!=slack]
    theta = np.zeros(nbus)
    theta[keep] = np.linalg.solve(B[np.ix_(keep,keep)], pinj[keep])
    flows = {}
    for name,f,t,x in branches:
        flows[name] = (theta[f]-theta[t])/x*sn
    return flows

def dispatch(Pdc):
    p = pmax*(Ltot+Pdc)/Pmax_tot
    pinj = np.zeros(nbus)
    for g,b in zip(p, gens.bus): pinj[int(b)]+=g
    for b,v in zip(loads.bus, loads.p_mw): pinj[int(b)]-=v
    pinj[2]-=Pdc
    return p, pinj

Pdc = 100.0
p, pinj = dispatch(Pdc)
f_manual = solve_flows(pinj, branches, nbus)

# validate with pandapower
net2 = pp.from_json('network.json')
net2.gen = net2.gen.iloc[0:0]
net2.sgen = net2.sgen.iloc[0:0]
net2.load = net2.load.iloc[0:0]
for b in range(nbus):
    if abs(pinj[b])>1e-9:
        pp.create_sgen(net2, b, p_mw=pinj[b])
pp.rundcpp(net2)
print(net2.res_bus)
print('ext grid p', net2.res_ext_grid.p_mw.values)
fl = net2.res_line.p_from_mw.values
ft = net2.res_trafo.p_hv_mw.values
print('line maxdiff', max(abs(fl[i]-f_manual['line_%d'%i]) for i in range(len(net.line))))
print('trafo maxdiff', max(abs(ft[i]-f_manual['trafo_%d'%i]) for i in range(len(net.trafo))))
print(sum(p), Ltot+Pdc)