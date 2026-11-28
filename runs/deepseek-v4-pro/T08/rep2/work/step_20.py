import json

answer = {
    "value": 103.09577864588731,
    "rigid_value": 77.77687500004072
}
with open('answer.json', 'w', encoding='utf-8') as f:
    json.dump(answer, f, indent=2)
    f.write('\n')
print(open('answer.json').read())
