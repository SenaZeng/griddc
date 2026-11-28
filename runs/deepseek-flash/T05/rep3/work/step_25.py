import pandas as pd
gens=pd.read_csv('generators.csv'); print(len(gens), gens.p_max_mw.sum())
import subprocess
r=subprocess.run(['python','-c','''
import pandas as pd
gens=pd.read_csv("generators.csv")
print(len(gens), gens.p_max_mw.sum(), gens.dtypes)
net=__import__("pandapower").from_json("network.json")
h=float(pd.read_csv("load_profile.csv").h.iloc[0])
print("h",h, "Ltot", (net.load.p_mw*h).sum())
'''],capture_output=True,text=True)
print(r.stdout, r.stderr[-500:])