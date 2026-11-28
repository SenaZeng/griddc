import json
ans = json.load(open('answer_draft.json'))
json.dump(ans, open('answer.json','w'), indent=1)
print(open('answer.json').read())