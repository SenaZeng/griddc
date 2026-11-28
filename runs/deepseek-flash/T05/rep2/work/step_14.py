import pickle
data,Dmax=pickle.load(open('data.pkl','rb'))
rows=sorted(((abs(a+b*Dmax)/l,br,out,a+b*Dmax,l,a,b) for (br,out),(a,b,l) in data.items()),reverse=True)
for r in rows[:15]: print(f'{r[0]:.5f} {r[1]:9s} out={str(r[2]):9s} flow={r[3]:8.2f} lim={r[4]:7.2f} a={r[5]:8.2f} b={r[6]:7.4f}')
print(len(rows))
