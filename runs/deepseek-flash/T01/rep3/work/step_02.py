import pandas as pd, json
print(open('task.json').read())
print(pd.read_csv('generators.csv'))
print(pd.read_csv('limits.csv'))
print(pd.read_csv('load_profile.csv'))
net=json.load(open('network.json'))
print(type(net), list(net.keys())[:20] if isinstance(net,dict) else '')
