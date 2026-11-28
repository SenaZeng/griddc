import pickle, numpy as np
data,Dmax=pickle.load(open('data.pkl','rb'))
rows=[]
for (br,out),(a,b,l) in data.items():
    f=a+b*Dmax
    rows.append((abs(f)/l, br, out, f, l, a, b))
rows.sort(reverse=True)
for r in rows[:20]:
    print(f'{r[0]:.6f} {r[1]:10s} out={str(r[2]):10s} flow={r[3]:9.3f} lim={r[4]:8.3f} a={r[5]:9.3f} b={r[6]:8.5f}')
