import pandapower as pp
net=pp.from_json('network.json')
print(net.shunt)
