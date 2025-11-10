import http.client

import requests

conn = http.client.HTTPSConnection("dev-qmnvft5mz0h777xb.us.auth0.com")

payload = '{"client_id":"RZ83XhErI6jX8ZRzgZdZYIsvkaCZvH74","client_secret":"AS9Cmo60Xx8JwCxNZu5jCIzz3h_qWgN2avC5kcS9RXt5YU0SLUycLe4RzWJiIzUq","audience":"https://dev-qmnvft5mz0h777xb.us.auth0.com/api/v2/","grant_type":"client_credentials"}'

headers = {"content-type": "application/json"}

conn.request("POST", "/oauth/token", payload, headers)

res = conn.getresponse()
data = res.read()


import json

dd = json.loads(data)
access_token = dd["access_token"]


API_URL = "http://localhost:8000/api/user/profile"  # your FastAPI endpoint

# ====== STEP 2: Call Protected API ======
headers = {"Authorization": f"Bearer {access_token}"}
resp = requests.get(API_URL, headers=headers)
print("🔒 API response:")
try:
    print(resp.status_code, resp.json())
except requests.exceptions.JSONDecodeError:
    print(resp.status_code, resp.text)
