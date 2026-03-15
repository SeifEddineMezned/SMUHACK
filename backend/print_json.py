import httpx
import json
import sys

BASE_URL = 'http://localhost:8000'

try:
    r = httpx.post(f'{BASE_URL}/content/spec', json={
        'student_id': 'student_seif_demo',
        'concept_id': 'recursion',
        'asset_types': ['slides', 'video_script']
    }, timeout=120.0)
    
    if r.status_code == 200:
        print(json.dumps(r.json(), indent=2))
    else:
        print(f"Error {r.status_code}: {r.text}")
except Exception as e:
    print(f"Exception: {e}")
