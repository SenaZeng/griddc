import pandapower as pp
net=pp.from_json('network.json')
print(net.gen[['bus','slack','slack_weight']])
print(net.sgen[['bus','in_service']])
print(net.ext_grid[['bus','in_service']])
