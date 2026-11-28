import pickle, pandas as pd
st=pickle.load(open('state.pkl','rb'))
print(st['Ltot'], st['Pt'], st['pmax'].sum(), st['pmax'])
gens=pd.read_csv('generators.csv'); print(gens.p_max_mw.sum(), len(gens))