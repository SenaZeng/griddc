x=257.4102500000004
print(round(x,8))
print(round(x,6))
print(round(x,5))
print(float(f'{x:.8f}'))
import json
print(json.dumps({'value': round(x,8)}))
print(json.dumps({'value': float(f'{x:.8f}')}))
print(json.dumps({'value': 257.41025}))
