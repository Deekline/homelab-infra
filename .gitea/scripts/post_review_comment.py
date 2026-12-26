import json
import os
import urllib.request

with open("review.md") as f:
    body = f.read()

payload = json.dumps({"body": body}).encode()

repo = os.environ["GITHUB_REPOSITORY"]
server_url = os.environ["GITHUB_SERVER_URL"]
pr_number = os.environ["PR_NUMBER"]

req = urllib.request.Request(
    f"{server_url}/api/v1/repos/{repo}/issues/{pr_number}/comments",
    data=payload,
    headers={
        "Authorization": f"token {os.environ['RENOVATE_TOKEN']}",
        "content-type": "application/json",
    },
    method="POST",
)
urllib.request.urlopen(req)
