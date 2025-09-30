import requests

# ------------------------------
# Config
# ------------------------------
ICD_BASE_URL = "https://id.who.int/icd/entity"
TOKEN_ENDPOINT = "https://icdaccessmanagement.who.int/connect/token"

CLIENT_ID = "2bab5943-e940-4e5b-8b86-e38c6eba9288_1b887fff-1bb3-4d59-855c-86b79ea19802"
CLIENT_SECRET = "X4VvuhkR2KKUnz0DFeB5U53P701prWmfwLuYErBzjSY="

# ------------------------------
# Auth
# ------------------------------
def get_icd_token():
    payload = {
        "client_id": CLIENT_ID,
        "client_secret": CLIENT_SECRET,
        "scope": "icdapi_access",
        "grant_type": "client_credentials",
    }
    headers = {"Content-Type": "application/x-www-form-urlencoded", "Accept-Language": "en"}
    resp = requests.post(TOKEN_ENDPOINT, data=payload, headers=headers)
    resp.raise_for_status()
    return resp.json()["access_token"]

# ------------------------------
# Simple TM2 search
# ------------------------------
def search_amavata(token):
    url = f"{ICD_BASE_URL}/search"
    params = {
        "q": "diabetes",
        "flatResults": "true",
        "limit": 5,
        "useFlexisearch": "true"
    }
    headers = {
        "Accept": "application/json",
        "Authorization": f"Bearer {token}",
        "API-Version": "v2"  # ⚡ Required header
    }
    resp = requests.get(url, headers=headers, params=params)
    print("Status code:", resp.status_code)
    print("Response:", resp.text)

# ------------------------------
# Main
# ------------------------------
if __name__ == "__main__":
    token = get_icd_token()
    search_amavata(token)
