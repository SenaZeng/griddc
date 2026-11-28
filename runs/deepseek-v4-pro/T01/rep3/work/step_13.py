import json
ans = {"value": 246.22997500016953}
with open('answer.json','w') as f:
    json.dump(ans, f)
print(open('answer.json').read())
