import pandas as pd, json
gens=pd.read_csv('generators.csv')
load=2973.975
total_pmax=gens.p_max_mw.sum()
print('total_pmax', total_pmax)
print('pmax-load', total_pmax-load)
# if all at max except gen_2: L = pmax-load -(100-gen2)
# with gen2=0 => L=?
print('L if gen2=0', total_pmax-load-100)
print('L if gen2=83.7185', total_pmax-load-100+83.7185)
print(total_pmax-load)
