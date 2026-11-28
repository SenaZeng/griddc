import json
answer = {
    "value": 216.01609065738924,
    "rigid_value": 205.2130959541063
}
with open('answer.json', 'w', encoding='utf-8') as f:
    json.dump(answer, f)
print(open('answer.json').read())
