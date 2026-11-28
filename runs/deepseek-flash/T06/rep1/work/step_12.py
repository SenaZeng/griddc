import pandas as pd
netloads = pd.read_csv('load_profile.csv')
import pandapower as pp
net=pp.from_json('network.json')
T0=net.load.p_mw.sum(); S=pd.read_csv('generators.csv').p_max_mw.sum()
load6=net.load.loc[net.load.bus==6,'p_mw'].sum()
gen6=pd.read_csv('generators.csv').query('bus==6').p_max_mw.sum()
print(T0,S,load6,gen6)
a=gen6*T0/S-load6
x=(146.99+load6)*S/gen6-T0
print(repr(a), repr(x))
print(a+gen6/S*x)
# also exact line9 flow at x via formula
