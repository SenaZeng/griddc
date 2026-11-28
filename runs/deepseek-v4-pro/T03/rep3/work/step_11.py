import pandapower as pp
net=pp.from_json('network.json')
print(net.load[['bus','p_mw','scaling','in_service']].to_string())
print(net.sgen[['bus','p_mw','scaling','in_service']].head())
print(net.gen[['bus','p_mw','scaling','in_service']].to_string())
