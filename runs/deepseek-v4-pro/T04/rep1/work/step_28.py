import json
with open('dispatch_candidate.json') as f:
    dispatch = json.load(f)
value = 202.3636509548267
answer = {"value": value, "dispatch": dispatch}
with open('answer.json','w') as f:
    json.dump(answer, f, indent=2)
print(json.dumps(answer, indent=2)[:500])
