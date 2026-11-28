import json, numpy as np
with open('intervals.json') as f: data=json.load(f)
ubs=[iv[1] for iv in data['intervals']]
print(max(ubs), min(ubs))