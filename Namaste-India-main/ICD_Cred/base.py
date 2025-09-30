import re
import requests
import json

# --- Token request ---
token_endpoint = 'https://icdaccessmanagement.who.int/connect/token'
client_id = '2bab5943-e940-4e5b-8b86-e38c6eba9288_1b887fff-1bb3-4d59-855c-86b79ea19802'
client_secret = 'X4VvuhkR2KKUnz0DFeB5U53P701prWmfwLuYErBzjSY='
scope = 'icdapi_access'
grant_type = 'client_credentials'

payload = {
    'client_id': client_id,
    'client_secret': client_secret,
    'scope': scope,
    'grant_type': grant_type
}
headers = {'Content-Type': 'application/x-www-form-urlencoded'}

resp = requests.post(token_endpoint, data=payload, headers=headers, verify=True)
access_token = resp.json()['access_token']

# --- ICD API search ---
headers = {
    'Authorization': f'Bearer {access_token}',
    'Accept': 'application/json',
    'Accept-Language': 'en',
    'API-Version': 'v2'
}
url = "https://id.who.int/icd/release/11/2025-01/mms/search"
params = {
    "q": "Internal burning sensation disorder",
    "flatResults": "true",
    "useFlexisearch": "true"
}
# params = {
#     "searchText": "Internal burning sensation disorder",
#     "flatResults": "true",
#     "useFlexisearch": "true"
# }

r = requests.get(url, headers=headers, params=params, verify=True)
data = r.json()
print(str(data))

