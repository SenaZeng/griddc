import pandapower as pp, pandas as pd, numpy as np, json

limits = pd.read_csv('limits.csv'); gens = pd.read_csv('generators.csv')
m = np.load('model.npz'); fl = np.load('flex.npz')
h = m['h']; L1 = float(m['L1'])
net0 = pp.from_json('network.json')
nb = len(net0.bus)
pmax = gens.p_max_mw.values
alpha = np.zeros(nb)
for bb,pm in zip(gens.bus.values,pmax): alpha[bb]+=pm/pmax.sum()

def flows(hh, x):
    net = pp.from_json('network.json')
    net.load.p_mw = net.load.p_mw.values*hh
    net.gen.p_mw = 0.0; net.sgen.p_mw = 0.0
    pp.create_load(net, bus=6, p_mw=x)
    for bb in range(nb):
        if alpha[bb]!=0: pp.create_sgen(net, bus=bb, p_mw=alpha[bb]*(L1*hh+x))
    pp.rundcpp(net)
    f=[]
    for bid in limits.branch_id:
        typ,idx = bid.split('_'); idx=int(idx)
        f.append(net.res_line.loc[idx,'p_from_mw'] if typ=='line' else net.res_trafo.loc[idx,'p_hv_mw'])
    return np.array(f)

F = limits.normal_mw.values
P = float(fl['P']); x = fl['x']
Pr = 205.2130959541063
# rigid binding hour
t = 6365-1
print('rigid hour 6365 max ratio:', np.abs(flows(h[t], Pr)/F).max())
# flexible: check all hours via formula already done; spot-check extreme hours
for t in [int(np.argmax(x)), int(np.argmin(x)), 0, 6364, int(np.argmax(h))]:
    ratio = np.abs(flows(h[t], x[t])/F).max()
    print('flex hour', t+1, 'x=', x[t], 'max ratio', ratio)

ans = {'value': P, 'rigid_value': Pr}
json.dump(ans, open('answer.json','w'))
print(open('answer.json').read())