import json
answer = {"value": 246.229975}
with open('answer.json', 'w', encoding='utf-8') as f:
    json.dump(answer, f)
print(open('answer.json').read())
