import pandapower as pp, pandas as pd
net=pp.from_json('network.json')
print('n line', len(net.line), 'n trafo', len(net.trafo))
print(net.line.index.tolist())
print(net.trafo.index.tolist())
