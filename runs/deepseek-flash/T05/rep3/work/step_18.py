import pickle
st=pickle.load(open('state.pkl','rb'))
Pmax=1.068073838581833e2
print((st['Ltot']+Pmax), st['Pt'], (st['Ltot']+Pmax)/st['Pt'])
print(st['Ltot']+Pmax)