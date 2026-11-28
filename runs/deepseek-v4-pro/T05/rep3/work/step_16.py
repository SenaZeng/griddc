import json
ans = {"constraints": [
    {"branch": "line_5", "outage": "trafo_0"},
    {"branch": "line_5", "outage": "line_21"}
]}
with open('answer.json', 'w', encoding='utf-8') as f:
    json.dump(ans, f, ensure_ascii=False, indent=2)
print(open('answer.json', encoding='utf-8').read())
