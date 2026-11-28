import numpy as np, pandas as pd, pickle
C=pickle.load(open('cases.pkl','rb'))['cases']
h=0.93; P=158.4
rec=[]
for key,(rows,a,c,lm) in C.items():
    A=h*np.asarray(a)+P*np.asarray(c); Lm=np.asarray(lm)
    for j in range(len(rows)):
        rec.append((key,int(rows[j]),A[j],Lm[j],abs(A[j])-Lm[j]))
d=pd.DataFrame(rec,columns=['case','row','flow','lim','exc']).sort_values('exc',ascending=False)
print(d.head(15).to_string())
print("worst per contingency:")
print(d.groupby('case').exc.max().sort_values(ascending=False).head(10))
print(d[d.case=='base'].sort_values('exc',ascending=False).head(5).to_string())