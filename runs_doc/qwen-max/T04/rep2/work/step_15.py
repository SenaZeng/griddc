import json
sol=json.load(open('solution.json'))
ans={"value": round(sol['D'],6), "dispatch": {k: round(v,6) for k,v in sol['dispatch'].items()}}
# keep exact power balance after rounding: adjust free unit sgen_1
L=2853.9900000000002
diff = (L+ans['value']) - sum(ans['dispatch'].values())
ans['dispatch']['sgen_1'] = round(ans['dispatch']['sgen_1']+diff,9)
json.dump(ans, open('answer.json','w'), indent=1)
print(json.dumps(ans,indent=1))
print('balance residual', sum(ans['dispatch'].values())-(L+ans['value']))