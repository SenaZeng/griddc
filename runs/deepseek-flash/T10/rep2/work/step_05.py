import pandapower as pp, numpy as np, pandas as pd
pd.set_option('display.width',250); pd.set_option('display.max_columns',50)
net = pp.from_json('network.json')
print(net.trafo[['from_bus','to_bus','hv_bus','lv_bus','sn_mva','tap_ratio','tap_pos','shift_degree','vk_percent','vkr_percent','i0_percent','pfe_kw']])
lim = pd.read_csv('limits.csv')
# check branch order matches
for i,r in lim.iterrows():
    bid=r.branch_id
    if bid.startswith('line'):
        j=int(bid.split('_')[1]); n=net.line.loc[j]
        assert (n.from_bus,n.to_bus)==(r.from_bus,r.to_bus), (bid, n.from_bus,n.to_bus)
    else:
        j=int(bid.split('_')[1]); n=net.trafo.loc[j]
        assert (n.hv_bus,n.lv_bus)==(r.from_bus,r.to_bus), (bid,n.hv_bus,n.lv_bus)
print('branch order ok')
print(net.load.p_mw.sum())
print(net._options.get('mode') if hasattr(net,'_options') else '')
