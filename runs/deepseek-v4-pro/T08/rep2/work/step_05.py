import pandapower as pp
net = pp.from_json('network.json')
print(net.ext_grid)
print(net.ext_grid[['bus','vm_pu','va_degree','in_service','slack_weight']])
print('gen count', len(net.gen), 'sgen count', len(net.sgen), 'ext_grid count', len(net.ext_grid))
print('net.gen buses', net.gen.bus.tolist())
print('net.sgen buses', net.sgen.bus.tolist())
