import numpy as np, pandas as pd, pickle, pandapower as pp
net = pp.from_json('network.json')
As=pickle.load(open('As.pkl','rb'))
print(np.abs(As[('line',9)]).max(), np.abs(As[('line',9)][6,:]).max(), np.abs(As[('line',9)]).round(2)[:3,:6])
print('nan?', np.isnan(As[('line',9)]).any())
