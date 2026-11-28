import pandapower as pd, pandapower as pp, pandas as pd
net = pp.from_json('network.json')
lim = pd.read_csv('limits.csv')
for _,r in lim.iterrows():
    t,i = r.branch_id.split('_'); i=int(i)
    if t=='line':
        f,to = net.line.at[i,'from_bus'], net.line.at[i,'to_bus']
    else:
        f,to = net.trafo.at[i,'hv_bus'], net.trafo.at[i,'lv_bus']
    if (f,to)!=(r.from_bus,r.to_bus):
        print('MISMATCH', r.branch_id, (f,to), (r.from_bus,r.to_bus))
print(net.line[['from_bus','to_bus','in_service']].to_string())
print(net.load[['bus','p_mw']].to_string())
print('total load', net.load.p_mw.sum())
print('total cap', pd.read_csv('generators.csv').p_max_mw.sum())