import numpy as np, pandas as pd
b=np.load('bounds.npz'); lows=b['lows']; highs=b['highs']; T=len(lows); P=157.3
defi=np.maximum(0.0, P-highs)
D=np.cumsum(defi)
print("max D(t)/6 =", D.max()/6, "at t=", D.argmax()+1)
print("max def", defi.max(), "at", defi.argmax()+1)
idx=np.where(defi>1e-9)[0]
print("hours with deficit:", (idx+1).tolist())
df=pd.DataFrame({'t':idx+1,'h':b['h'][idx],'hi':highs[idx].round(2),'def':defi[idx].round(3),'D':D[idx].round(2),'D/6':(D[idx]/6).round(3)})
print(df.to_string())
print("sched phi*P =", 0.05667611290773803*P)
