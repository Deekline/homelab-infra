import pathlib
import re
import subprocess
import sys

PRIVATE_IPV4 = re.compile(
    r"(?<![0-9.])"
    r"(?:10\.\d{1,3}|192\.168|172\.(?:1[6-9]|2\d|3[01]))\.\d{1,3}\.\d{1,3}"
    r"(?![0-9.]|/\d)"
)
ENCRYPTED = re.compile(r"(\.sops\.[^/]+|secrets\.yaml)$")

allowlist_path = pathlib.Path(".gitea/literal-ip-allowlist")
allowed = {
    line.strip()
    for line in allowlist_path.read_text().splitlines()
    if line.strip()
}

files = subprocess.run(
    ["git", "ls-files", "-z"], check=True, capture_output=True, text=True
).stdout.split("\0")

failures = []
for name in filter(None, files):
    if name in allowed or ENCRYPTED.search(name):
        continue
    try:
        text = pathlib.Path(name).read_text()
    except (UnicodeDecodeError, FileNotFoundError, IsADirectoryError):
        continue
    for number, line in enumerate(text.splitlines(), 1):
        if PRIVATE_IPV4.search(line):
            failures.append(f"{name}:{number}: literal private IP, use a ${{VAR}} from cluster-vars")

for failure in failures:
    print(failure)
for name in sorted(allowed):
    if not pathlib.Path(name).exists():
        print(f"{allowlist_path}: {name} no longer exists, remove it")
        failures.append(name)
sys.exit(1 if failures else 0)
