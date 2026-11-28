import pandapower as pp, numpy as np, pandas as pd, json

net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
lim = pd.read_csv('limits.csv')
prof = pd.read_csv('load_profile.csv')
h = prof['h'].values

nb = len(net.bus)
load_base = np.zeros(nb)
for _, r in net.load.iterrows():
    load_base[int(r.bus)] += r.p_mw * r.scaling
Lbg = load_base.sum()
G_b = np.zeros(nb)
for _, r in gens.iterrows():
    G_b[int(r.bus)] += r.p_max_mw
G = G_b.sum()
share = G_b / G

# branch order: lines by index then trafos by index
line_ids = net.line.index.values
trafo_ids = net.trafo.index.values
branch_names = [f'line_{i}' for i in line_ids] + [f'trafo_{i}' for i in trafo_ids]
assert set(branch_names) == set(lim.branch_id), (set(branch_names)^set(lim.branch_id))
lim = lim.set_index('branch_id').loc[branch_names]
normal = lim['normal_mw'].values
emerg = lim['emergency_mw'].values

# check limits from/to match network
for k, i in enumerate(line_ids):
    assert lim.from_bus.values[k]==net.line.at[i,'from_bus'] and lim.to_bus.values[k]==net.line.at[i,'to_bus']
for k, i in enumerate(trafo_ids):
    j = len(line_ids)+k
    assert lim.from_bus.values[j]==net.trafo.at[i,'hv_bus'] and lim.to_bus.values[j]==net.trafo.at[i,'lv_bus']

def flows_from_net(net):
    return np.concatenate([net.res_line.p_from_mw.values, net.res_trafo.p_hv_mw.values])

# zero everything
net.load['p_mw'] = 0.0
net.gen['p_mw'] = 0.0
net.sgen['p_mw'] = 0.0
net.ext_grid['p_mw'] = 0.0
pp.rundcpp(net)
f0 = flows_from_net(net)
print('f0 max', np.abs(f0).max())

# sensitivity: 1 MW load at bus b, slack picks up
M = np.zeros((len(branch_names), nb))
for b in range(nb):
    net.load['p_mw'] = 0.0
    net.load.at[0,'bus'] = b
    net.load.at[0,'p_mw'] = 1.0
    pp.rundcpp(net)
    M[:, b] = -flows_from_net(net)   # flow per +1 injection at b (balanced at slack)
net.load.at[0,'bus'] = 0

# verify linearity with a random balanced injection
rng = np.random.default_rng(0)
p = rng.normal(size=nb); p -= p.sum()
net.load['p_mw'] = 0.0
net.gen['p_mw'] = 0.0
net.sgen['p_mw'] = 0.0
# put positive as gen(sgen), negative as load
net.sgen['p_mw'] = 0.0
for b in range(nb):
    if p[b] > 0:
        net.sgen.at[0,'bus']=b; net.sgen.at[0,'p_mw']=p[b]
# use multiple: easier set loads negative part
net.load['p_mw']=0.0
# assign each bus via loads (negative p means load)
net.load = net.load.iloc[:0].copy()
for b in range(nb):
    if p[b] < 0:
        net.load.loc[len(net.load)] = [None,b,-p[b],0.0,1.0,True,None,False]
net.sgen = net.sgen.iloc[:0].copy()
for b in range(nb):
    if p[b] > 0:
        net.sgen.loc[len(net.sgen)] = {'bus':b,'p_mw':p[b],'q_mvar':0.0,'scaling':1.0,'in_service':True}
pp.rundcpp(net)
fcheck = flows_from_net(net)
print('linearity err', np.abs(fcheck - (M@p + f0)).max())
np.save('M.npy', M); np.save('f0.npy', f0)
json.dump({'branch_names':branch_names,'normal':normal.tolist(),'Lbg':Lbg,'G':G,'share':share.tolist(),'load_base':load_base.tolist(),'h':h.tolist()}, open('model.json','w'))