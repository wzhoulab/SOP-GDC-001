"""Retrieve only the identified Formal assets via the existing Git credential route."""
import hashlib
import json
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener


class AssetRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        redirected = super().redirect_request(req, fp, code, msg, headers, newurl)
        if redirected is not None and urlsplit(newurl).hostname != "api.github.com":
            redirected.remove_header("Authorization")
        return redirected


destination = Path(sys.argv[1])
destination.mkdir(parents=True, exist_ok=True)
credential = subprocess.run(
    ["git", "credential", "fill"],
    input="protocol=https\nhost=github.com\npath=wzhoulab/SOP-GDC-001.git\n\n",
    text=True, capture_output=True, check=True,
)
fields = dict(line.split("=", 1) for line in credential.stdout.splitlines() if "=" in line)
token = fields.get("password")
if not token:
    raise SystemExit("Configured GitHub credential route did not provide authentication.")
opener = build_opener(AssetRedirect())
assets = [
    (593539010, "SOP-GDC-001-v1.1.0.tar.gz", "7cd12d9955a34a68b9dd44ecbea56349e28cdb939563a38f9a2d105df6e8497f"),
    (593539014, "SOP-GDC-001-v1.1.0.tar.gz.sha256", "b52ce441f177986046efdcabe94a08051d46653616cdaf6faf43a27eb038d3a6"),
]
for asset_id, name, expected in assets:
    path = destination / name
    if path.exists():
        raise SystemExit(f"Refusing to overwrite retained asset: {name}")
    request = Request(
        f"https://api.github.com/repos/wzhoulab/SOP-GDC-001/releases/assets/{asset_id}",
        headers={"Authorization": f"Bearer {token}", "Accept": "application/octet-stream", "User-Agent": "SOP-GDC-001-Stage-C-validation"},
    )
    with opener.open(request, timeout=180) as response:
        content = response.read()
    actual = hashlib.sha256(content).hexdigest()
    if actual != expected:
        raise SystemExit(f"Formal asset identity mismatch: {name}; SHA-256 {actual}")
    path.write_bytes(content)
    print(json.dumps({"release": "v1.1.0", "asset_id": asset_id, "name": name, "bytes": len(content), "sha256": actual, "result": "PASS"}))
