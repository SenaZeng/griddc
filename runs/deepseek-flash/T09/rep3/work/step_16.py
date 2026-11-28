import pandas as pd, numpy as np
gens=pd.read_csv('generators.csv')
print(gens.dtypes)
Pmax_tot=gens.p_max_mw.sum(); print(repr(Pmax_tot))
a=gens.groupby('bus').p_max_mw.sum()
print(a)
print(a/Pmax_tot)
