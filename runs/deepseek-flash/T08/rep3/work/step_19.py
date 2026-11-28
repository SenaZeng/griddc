import numpy as np, pandas as pd, json
sol=np.load('sol.npy'); T=24; P=sol[0]; d=sol[1:25]; r=sol[25:49]
phi,rho,D=0.3,0.15,4
C=np.cumsum(d); R=np.cumsum(r)
def C_at(t): return C[t-1] if t>=1 else 0.0
ok=True
for t in range(1,T+1):
    assert -1e-9<=d[t-1]<=phi*P+1e-9, (t,d[t-1])
    assert -1e-9<=r[t-1]<=rho*P+1e-9, (t,r[t-1])
    cm4=C_at(t-D)
    if not (cm4-1e-9<=R[t-1]<=C[t-1]+1e-9): ok=False; print("viol",t,cm4,R[t-1],C[t-1])
print("cum ok",ok, "R(T)-C(T)=",R[-1]-C[-1])
print("P",P,"d>0 at hours",[i+1 for i in range(T) if d[i]>1e-6],"r>0 at",[i+1 for i in range(T) if r[i]>1e-6])
ans={"value": round(float(P),6), "rigid_value": round(77.77687500000171,6)}
json.dump(ans,open('answer.json','w'),indent=1)
print(open('answer.json').read())
