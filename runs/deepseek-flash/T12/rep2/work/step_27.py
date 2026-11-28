import numpy as np
b=np.load('bounds.npz'); highs=b['highs']; P=157.3; T=len(highs)
defi=P-highs
u=8.915152560387194
best=[]
for w in [1,2,3,4,5,6,7,8]:
    s=np.array([defi[max(0,t-w+1):t+1].sum() for t in range(T)])
    print(w, "max window sum/w =", round(s.max()/w,6), "at", s.argmax()+1)
# 6-window sums
s6=np.array([defi[max(0,t-5):t+1].sum() for t in range(T)])
print(np.round(s6[32:50],4), np.round(s6[32:50]/6,4))
print("u*6=",u*6)
print("def 33..45 sum:", defi[32:45].sum(), "def 33..44:",defi[32:44].sum())
print("def 40..45:",defi[39:45].sum(),"def 41..45:",defi[40:45].sum(), "def 36..41:",defi[35:41].sum())
