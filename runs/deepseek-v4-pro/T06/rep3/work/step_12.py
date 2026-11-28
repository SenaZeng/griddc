P_bg=2809.53; G=3405.0; load6=123.225; max6=300.0; lim=146.99
# flow = max6*(P_bg+x)/G - load6
# lim = max6*(P_bg+x)/G - load6
x = (lim + load6)*G/max6 - P_bg
print(x)
print((lim + load6)*G/300 - P_bg)
