import numpy as np
b=np.load('bounds.npz'); lows=b['lows']; highs=b['highs']; T=len(lows); P=157.3
D=np.cumsum(P-highs)
print("max D(t)/6=", D.max()/6, "at t=",D.argmax()+1)
print("phi from LP*P =", 0.05667611290773803*P)
# also compute per-window check
print("D at some points:", D[[40,41,42,43,44,45,60,70,116,167]].round(3))
