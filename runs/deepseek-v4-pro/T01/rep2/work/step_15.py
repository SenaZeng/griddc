import pandapower as pp, pandas as pd
net = pp.from_json('network.json')
print('load in_service counts', net.load['in_service'].value_counts(dropna=False).to_dict())
print('gen in_service counts', net.gen['in_service'].value_counts(dropna=False).to_dict())
print('sgen in_service counts', net.sgen['in_service'].value_counts(dropna=False).to_dict())
print('ext in_service counts', net.ext_grid['in_service'].value_counts(dropna=False).to_dict())
print('line in_service counts', net.line['in_service'].value_counts(dropna=False).to_dict())
print('trafo in_service counts', net.trafo['in_service'].value_counts(dropna=False).to_dict())
