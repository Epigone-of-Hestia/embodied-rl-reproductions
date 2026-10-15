"""Cloud-only bounded range probes of GitHub's own DNS-returned CDN IPs."""
import concurrent.futures
import json
import requests
import socket
import subprocess
import sys
import urllib.parse

token_response = requests.get(sys.argv[1], timeout=15)
token_response.raise_for_status()
token = token_response.text.strip()
headers = {"Authorization": "Bearer " + token, "Accept": "application/vnd.github+json"}
base = "https://api.github.com/repos/Epigone-of-Hestia/embodied-rl-reproductions"
assets = requests.get(base + "/releases/413547883/assets?per_page=100", headers=headers, timeout=30).json()
asset = next(a for a in assets if a["name"] == "payload.tar.gz.part001")
r = requests.get(asset["url"], headers={**headers, "Accept": "application/octet-stream"},
                 stream=True, allow_redirects=False, timeout=30)
if r.status_code not in (301, 302, 303, 307):
    raise RuntimeError("Expected signed redirect")
url = r.headers["Location"]
r.close()
host = urllib.parse.urlsplit(url).hostname
if host != "release-assets.githubusercontent.com" or not url.startswith("https://"):
    raise RuntimeError("Unexpected asset host")
ips = sorted({x[4][0] for x in socket.getaddrinfo(host, 443, socket.AF_INET)})


def probe(ip):
    p = subprocess.run(["curl", "--silent", "--connect-timeout", "5", "--max-time", "15",
                        "--resolve", host + ":443:" + ip, "--range", "0-1048575", "--output", "/dev/null",
                        "--write-out", "%{http_code} %{size_download} %{speed_download} %{time_total}", url],
                       capture_output=True, text=True, timeout=25)
    return {"ip": ip, "returncode": p.returncode, "statistics": p.stdout}


with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
    for result in pool.map(probe, ips):
        print(json.dumps(result), flush=True)
