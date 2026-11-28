import pandapower as pp
net0 = pp.from_json('network.json')
print(net0.line.columns.tolist())
print(net0.line[['parallel']].value_counts() if 'parallel' in net0.line else 'no parallel')
print(net0.trafo.columns.tolist())
print(net0.trafo[['parallel']].value_counts() if 'parallel' in net0.trafo else 'no parallel trafo')
print(net0.bus[['vn_kv']].value_counts())
