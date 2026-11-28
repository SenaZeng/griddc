import json
answer = {
    "constraints": [
        {"branch": "line_5", "outage": "line_21"},
        {"branch": "line_5", "outage": "trafo_0"}
    ]
}
with open('answer.json', 'w', encoding='utf-8') as f:
    json.dump(answer, f, ensure_ascii=False, indent=2)
print(open('answer.json').read())
