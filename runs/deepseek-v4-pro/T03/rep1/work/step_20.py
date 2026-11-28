import pandas as pd
df=pd.read_csv('generators.csv')
print(df.p_max_mw.sum())
print(df.p_max_mw.dtype)
print(df)
print('base load total')
import pandapower as pp
net=pp.from_json('network.json')
print(net.load.p_mw.sum())
print(net.load[net.load.bus==1])
