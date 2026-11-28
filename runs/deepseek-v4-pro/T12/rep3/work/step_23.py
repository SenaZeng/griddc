import json
phi = 0.05667611290773846
with open('answer.json','w') as f:
    json.dump({'value': phi}, f)
print(open('answer.json').read())
