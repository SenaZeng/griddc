import json
r = json.load(open('lp_result.json'))
ans = {"value": r['P'], "dispatch": r['dispatch']}
json.dump(ans, open('answer.json','w'), indent=1)
print(open('answer.json').read())