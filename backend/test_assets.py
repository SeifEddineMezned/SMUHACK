import httpx
import json

BASE_URL = 'http://localhost:8000'

payload = {
    'student_id': 'student_seif_demo',
    'concept_id': 'recursion',
    'asset_types': ['slides', 'video', 'podcast', 'quiz']
}

try:
    print("Fetching Slides...")
    r = httpx.post(f'{BASE_URL}/assets/slides', json=payload, timeout=120.0)
    if r.status_code == 200:
        print(json.dumps(r.json(), indent=2))
    else:
        print(f"Error {r.status_code}: {r.text}")
        
    print("\nFetching Video Spec...")
    r = httpx.post(f'{BASE_URL}/assets/video-spec', json=payload, timeout=120.0)
    if r.status_code == 200:
        print(json.dumps(r.json(), indent=2))
    else:
        print(f"Error {r.status_code}: {r.text}")
        
    print("\nFetching Podcast Spec...")
    r = httpx.post(f'{BASE_URL}/assets/podcast', json=payload, timeout=120.0)
    if r.status_code == 200:
        print(json.dumps(r.json(), indent=2))
    else:
        print(f"Error {r.status_code}: {r.text}")
except Exception as e:
    print(f"Exception: {e}")
