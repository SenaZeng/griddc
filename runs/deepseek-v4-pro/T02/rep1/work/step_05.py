import pandapower as pp
import pandas as pd
from pathlib import Path
net=pp.from_json('network.json')
print('load cols', net.load.columns.tolist())
print(net.load.to_string())
limits=pd.read_csv('limits.csv')
print('limits full:')
print(limits.to_string())
print('lines:', len(net.line), 'trafos:', len(net.trafo))
