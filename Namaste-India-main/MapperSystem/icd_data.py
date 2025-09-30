import requests


ICD_BASE_URL = "https://id.who.int/icd/release/11/2025-01/mms"


def get_icd_token():
    token_endpoint = "https://icdaccessmanagement.who.int/connect/token"
    client_id = '2bab5943-e940-4e5b-8b86-e38c6eba9288_1b887fff-1bb3-4d59-855c-86b79ea19802'
    client_secret = 'X4VvuhkR2KKUnz0DFeB5U53P701prWmfwLuYErBzjSY='
    payload = {
        "client_id": client_id,
        "client_secret": client_secret,
        "scope": "icdapi_access",
        "grant_type": "client_credentials",
    }
    headers = {"Content-Type": "application/x-www-form-urlencoded"}
    resp = requests.post(token_endpoint, data=payload, headers=headers)
    resp.raise_for_status()
    return resp.json()["access_token"]

def make_headers(token):
    return {
        "Accept": "application/json",
        "Authorization": f"Bearer {token}",
        "Accept-Language": "en",
        "API-Version": "v2"
    }

def search_icd(term, token, limit=5):
    search_url = f"{ICD_BASE_URL}/search"
    autocode_url= f"{ICD_BASE_URL}/autocode"
    search_params = {
    "q": term,
    "flatResults": "true",
    "limit": limit,
    "useFlexisearch": "true"   # <-- enables flexible search
    }
    auto_params = {
        "searchText": "Internal burning sensation disorder",
        "flatResults": "true",
        "useFlexisearch": "true"
    }
    resp = requests.get(search_url, headers=make_headers(token), params=search_params)
    if resp.status_code == 200:
        return resp.json().get("destinationEntities", [])
    return []
