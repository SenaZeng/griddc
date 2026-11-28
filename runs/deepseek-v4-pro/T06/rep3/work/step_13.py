import json
ans = {"value": 257.41025}
with open('answer.json','w') as f:
    json.dump(ans, f)
print(open('answer.json').read())