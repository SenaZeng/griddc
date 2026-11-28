import pandapower as pp, pandas as pd, numpy as np, json
net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv'); lim = pd.read_csv('limits.csv')
print(gens.head(12)); print(net.gen[['bus','max_p_mw','min_p_mw']].values.T)
print(net.sgen.bus.values, net.ext_grid.bus.values)
# check bus match for gens
gbus = list(net.gen.bus.values)+list(net.sgen.bus.values)+list(net.ext_grid.bus.values)
print('csv buses', gens.bus.values.tolist())
print('net buses', gbus)
# check limits mapping
for _,r in lim.iterrows():
    k,i = r.branch_id.split('_'); i=int(i)
    el = net.line if k=='line' else net.trafo
    fb,tb = (el.from_bus[i], el.to_bus[i]) if k=='line' else (el.hv_bus[i], el.lv_bus[i])
    if fb!=r.from_bus or tb!=r.to_bus: print('MISMATCH', r.branch_id, fb,tb, r.from_bus,r.to_bus)
print('done check')