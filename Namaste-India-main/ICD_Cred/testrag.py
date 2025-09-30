import requests

# Your WHO ICD API credentials
CLIENT_ID = "2bab5943-e940-4e5b-8b86-e38c6eba9288_1b887fff-1bb3-4d59-855c-86b79ea19802"
CLIENT_SECRET = "X4VvuhkR2KKUnz0DFeB5U53P701prWmfwLuYErBzjSY="

# Step 1: Get OAuth2 token
token_url = "https://icdaccessmanagement.who.int/connect/token"
data = {
    "client_id": CLIENT_ID,
    "client_secret": CLIENT_SECRET,
    "scope": "icdapi_access",
    "grant_type": "client_credentials"
}

resp = requests.post(token_url, data=data, headers={"Content-Type": "application/x-www-form-urlencoded"})
resp.raise_for_status()
token = resp.json().get("access_token")

if not token:
    print("❌ Failed to get access token:", resp.text)
    exit()

headers = {
    "Authorization": f"Bearer {token}",
    "Accept": "application/json",
    "API-Version": "v2",       # ✅ REQUIRED
    "Accept-Language": "en"    # ✅ Ensure English results
}

# Step 2: Search ICD-11 for "Amavata" restricted to Traditional Medicine (Chapter 26)
search_url = "https://id.who.int/icd/release/11/2025-01/mms/search"
params = {
    "q": "Amavata",
    "chapterFilter": "26",   # ✅ restrict to Traditional Medicine (TM2)
    "flatResults": "true"
}

res = requests.get(search_url, headers=headers, params=params)

if res.status_code == 200:
    results = res.json()
    print("✅ Search results for Amavata in Chapter 26 (TM2):")

    if results.get("destinationEntities"):
        for item in results["destinationEntities"]:
            # Handle both dict and string cases for title
            title = item.get("title")
            if isinstance(title, dict):
                title = title.get("@value", "No title")
            elif isinstance(title, str):
                title = title
            else:
                title = "No title"

            print(f"- {item.get('id', 'No ID')} | {title}")
    else:
        print("⚠️ No results found. Try searching with English equivalent (e.g., 'Rheumatoid arthritis pattern').")
else:
    print("❌ Error:", res.status_code, res.text)
