import pandapower as pp, pandas as pd
net=pp.from_json('network.json')
lim=pd.read_csv('limits.csv')
print('line bus match', (net.line.from_bus.to_numpy()==lim[lim.branch_id.str.startswith('line')]['from_bus'].to_numpy()).all(), (net.line.to_bus.to_numpy()==lim[lim.branch_id.str.startswith('line')]['to_bus'].to_numpy()).all())
print('trafo bus match', (net.trafo.hv_bus.to_numpy()==lim[lim.branch_id.str.startswith('trafo')]['from_bus'].to_numpy()).all(), (net.trafo.lv_bus.to_numpy()==lim[lim.branch_id.str.startswith('trafo')]['to_bus'].to_numpy()).all())
print(net.line[['from_bus','to_bus']].head())
print(net.trafo[['hv_bus','lv_bus']].head())
