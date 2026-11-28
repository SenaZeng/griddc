import json
with open('answer.json') as f:
    data=json.load(f)
print(data)
print(type(data['value']))
