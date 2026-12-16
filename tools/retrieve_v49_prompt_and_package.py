#!/usr/bin/env python3
"""Retrieve the owner-supplied v49 prompt and package through GitHub Actions."""
import hashlib, http.cookiejar, json, os, re, urllib.error, urllib.parse, urllib.request, zipfile
from pathlib import Path

OUT = Path("v49-drive-review-inputs")
OUT.mkdir(parents=True, exist_ok=True)
MAX_BYTES = 512 * 1024 * 1024
USER_AGENT = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/131 Safari/537.36"
PROMPT_ID = os.environ["DRIVE_FILE_ID_1"]
PACKAGE_ID = os.environ["DRIVE_FILE_ID_2"]

def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest(), path.stat().st_size

def oauth_token():
    raw_client = os.environ.get("GOOGLE_DRIVE_OAUTH_CLIENT_JSON", "").strip()
    raw_refresh = os.environ.get("GOOGLE_DRIVE_REFRESH_TOKEN", "").strip()
    if not raw_client or not raw_refresh:
        print("DRIVE_OAUTH_AVAILABLE=false")
        return None
    try:
        doc = json.loads(raw_client)
        client = doc.get("installed") or doc.get("web") or doc
        try:
            ref_doc = json.loads(raw_refresh)
        except json.JSONDecodeError:
            ref_doc = raw_refresh
        refresh = ref_doc.get("refresh_token") if isinstance(ref_doc, dict) else ref_doc
        form = urllib.parse.urlencode({
            "client_id": client["client_id"],
            "client_secret": client["client_secret"],
            "refresh_token": refresh,
            "grant_type": "refresh_token",
        }).encode()
        req = urllib.request.Request(
            client.get("token_uri") or "https://oauth2.googleapis.com/token",
            data=form,
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=45) as resp:
            token = json.loads(resp.read()).get("access_token")
        print("DRIVE_OAUTH_REFRESH=" + ("PASS" if token else "FAIL"))
        return token
    except Exception as exc:
        print("DRIVE_OAUTH_REFRESH=UNAVAILABLE_" + type(exc).__name__)
        return None

TOKEN = oauth_token()

def metadata(file_id, index):
    if not TOKEN:
        return None
    url = "https://www.googleapis.com/drive/v3/files/" + urllib.parse.quote(file_id, safe="") + "?" + urllib.parse.urlencode({
        "fields": "id,name,mimeType,size,md5Checksum", "supportsAllDrives": "true"
    })
    req = urllib.request.Request(url, headers={"Authorization": "Bearer " + TOKEN, "Accept": "application/json", "User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=45) as resp:
            data = json.loads(resp.read())
        print(f"DRIVE_FILE_{index}_METADATA=PASS")
        return data
    except urllib.error.HTTPError as exc:
        print(f"DRIVE_FILE_{index}_METADATA_HTTP={exc.code}")
    except Exception as exc:
        print(f"DRIVE_FILE_{index}_METADATA=UNAVAILABLE_{type(exc).__name__}")
    return None

def oauth_media(file_id, index, path):
    if not TOKEN:
        return None
    url = "https://www.googleapis.com/drive/v3/files/" + urllib.parse.quote(file_id, safe="") + "?alt=media&supportsAllDrives=true"
    req = urllib.request.Request(url, headers={"Authorization": "Bearer " + TOKEN, "User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=300) as resp:
            body = resp.read(MAX_BYTES + 1)
        if not body or len(body) > MAX_BYTES:
            raise RuntimeError("MEDIA_SIZE_INVALID")
        path.write_bytes(body)
        return {"method": "google_drive_api_oauth", "content_type": None}
    except urllib.error.HTTPError as exc:
        print(f"DRIVE_FILE_{index}_OAUTH_MEDIA_HTTP={exc.code}")
    except Exception as exc:
        print(f"DRIVE_FILE_{index}_OAUTH_MEDIA=UNAVAILABLE_{type(exc).__name__}")
    path.unlink(missing_ok=True)
    return None

def public_media(file_id, index, path):
    jar = http.cookiejar.CookieJar()
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
    urls = [
        ("drive_uc", "https://drive.google.com/uc?" + urllib.parse.urlencode({"export": "download", "id": file_id})),
        ("drive_usercontent", "https://drive.usercontent.google.com/download?" + urllib.parse.urlencode({"export": "download", "id": file_id})),
    ]
    last = "NO_RESPONSE"
    for label, url in urls:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with opener.open(req, timeout=300) as resp:
                body = resp.read(MAX_BYTES + 1)
                ctype = resp.headers.get("Content-Type", "")
                disposition = resp.headers.get("Content-Disposition", "")
            if not body or len(body) > MAX_BYTES:
                last = "EMPTY_OR_TOO_LARGE"
                continue
            # Retry a Drive confirmation page when present.
            m = re.search(rb'name="confirm"\s+value="([^"]+)', body[:256 * 1024], re.I)
            cookie = next((c.value for c in jar if c.name.startswith("download_warning_")), None)
            confirmation = m.group(1).decode("ascii", "ignore") if m else cookie
            looks_html = "text/html" in ctype.lower() or body.lstrip()[:32].lower().startswith((b"<!doctype html", b"<html", b"<head", b"<body"))
            if looks_html and confirmation:
                retry = "https://drive.usercontent.google.com/download?" + urllib.parse.urlencode({
                    "id": file_id, "export": "download", "confirm": confirmation
                })
                req = urllib.request.Request(retry, headers={"User-Agent": USER_AGENT})
                with opener.open(req, timeout=300) as resp:
                    retry_body = resp.read(MAX_BYTES + 1)
                    retry_type = resp.headers.get("Content-Type", "")
                    retry_disp = resp.headers.get("Content-Disposition", "")
                if retry_body:
                    body, ctype, disposition = retry_body, retry_type, retry_disp
                    label += "_confirmed"
                    looks_html = "text/html" in ctype.lower() or body.lstrip()[:32].lower().startswith((b"<!doctype html", b"<html", b"<head", b"<body"))
            if looks_html:
                low = body[:256 * 1024].lower()
                if b"request access" in low or b"you need access" in low or b"access denied" in low:
                    last = "PERMISSION_DENIED"
                elif b"sign in" in low or b"sign-in" in low:
                    last = "LOGIN_REQUIRED"
                else:
                    last = "HTML_NOT_FILE_CONTENT"
                continue
            path.write_bytes(body)
            return {"method": label, "content_type": ctype, "content_disposition": disposition}
        except urllib.error.HTTPError as exc:
            last = "HTTP_" + str(exc.code)
        except Exception as exc:
            last = "ERROR_" + type(exc).__name__
    print(f"DRIVE_FILE_{index}_PUBLIC_MEDIA={last}")
    return None

def retrieve(file_id, index, path):
    meta = metadata(file_id, index)
    result = oauth_media(file_id, index, path)
    if result is None:
        result = public_media(file_id, index, path)
    if result is None:
        raise RuntimeError("DRIVE_FILE_RETRIEVAL_FAILED")
    sha, size = digest(path)
    print(f"DRIVE_FILE_{index}_DOWNLOAD=PASS")
    print(f"DRIVE_FILE_{index}_METHOD={result['method']}")
    print(f"DRIVE_FILE_{index}_BYTES={size}")
    print(f"DRIVE_FILE_{index}_SHA256={sha}")
    print(f"DRIVE_FILE_{index}_CONTENT_TYPE={result.get('content_type') or (meta or {}).get('mimeType') or 'unknown'}")
    return {"status": "PASS", "bytes": size, "sha256": sha, "method": result["method"], "drive_name": (meta or {}).get("name"), "drive_mime_type": (meta or {}).get("mimeType"), "content_type": result.get("content_type") or (meta or {}).get("mimeType")}

records = []
prompt_path = OUT / "01_prompt.txt"
package_path = OUT / "02_v49_package.zip"
for index, file_id, path in [(1, PROMPT_ID, prompt_path), (2, PACKAGE_ID, package_path)]:
    try:
        rec = retrieve(file_id, index, path)
        rec["index"] = index
        rec["drive_file_id"] = file_id
        records.append(rec)
    except Exception as exc:
        path.unlink(missing_ok=True)
        records.append({"index": index, "drive_file_id": file_id, "status": "FAIL", "error": type(exc).__name__ + ":" + str(exc)})
        print(f"DRIVE_FILE_{index}_DOWNLOAD=FAIL")

# Treat file 1 as text prompt, not as a ZIP archive.
prompt_ok = False
prompt_text = ""
if prompt_path.exists():
    raw = prompt_path.read_bytes()
    try:
        prompt_text = raw.decode("utf-8-sig")
        htmlish = prompt_text.lstrip().lower().startswith(("<!doctype html", "<html", "<head", "<body"))
        prompt_ok = bool(prompt_text.strip()) and not htmlish and "\x00" not in prompt_text and len(prompt_text) <= 2_000_000
        has_v49 = ("v49" in prompt_text.lower() or "v 49" in prompt_text.lower() or "package version 49" in prompt_text.lower())
        has_topic = "SARGuardian" in prompt_text and ("review" in prompt_text.lower() or "reviewing" in prompt_text.lower())
        prompt_ok = prompt_ok and has_v49 and has_topic
        (OUT / "01_prompt_decoded.txt").write_text(prompt_text, encoding="utf-8")
        print("DRIVE_FILE_1_UTF8=" + ("PASS" if prompt_ok else "FAIL"))
        print("DRIVE_FILE_1_V49_PROMPT_EVIDENCE=" + ("PASS" if has_v49 and has_topic else "FAIL"))
    except UnicodeDecodeError:
        print("DRIVE_FILE_1_UTF8=FAIL")
else:
    print("DRIVE_FILE_1_UTF8=UNAVAILABLE")

# Treat file 2 as the v49 review ZIP.
package_ok = False
package_details = {}
if package_path.exists():
    try:
        with zipfile.ZipFile(package_path) as z:
            bad = z.testzip()
            names = z.namelist()
            required = ["00_START_HERE_REVIEWER_GUIDE.md", "01_PASTE_THIS_PROMPT_TO_REVIEWING_AI.txt", "MANIFEST.sha256"]
            required_ok = {n: any(Path(x).name == n for x in names) for n in required}
            root_prompt = next((x for x in names if Path(x).name == "01_PASTE_THIS_PROMPT_TO_REVIEWING_AI.txt"), None)
            root_guide = next((x for x in names if Path(x).name == "00_START_HERE_REVIEWER_GUIDE.md"), None)
            internal_prompt = z.read(root_prompt).decode("utf-8-sig") if root_prompt else ""
            guide_text = z.read(root_guide).decode("utf-8-sig") if root_guide else ""
            package_ok = bad is None and len(names) == 57 and all(required_ok.values()) and "v49" in guide_text.lower() and "14ad" in guide_text.lower()
            if prompt_ok and internal_prompt:
                same = prompt_text.replace("\r\n","\n").strip() == internal_prompt.replace("\r\n","\n").strip()
                print("PROMPT_DRIVE_FILE_MATCHES_PACKAGE_COPY=" + ("PASS" if same else "DIFFERS"))
                package_details["prompt_copy_exact_match"] = same
            package_details.update({
                "zip_crc": "PASS" if bad is None else "FAIL",
                "member_count": len(names),
                "required_review_files": required_ok,
                "version_49_evidence": {
                    "guide_mentions_v49": "v49" in guide_text.lower(),
                    "guide_mentions_14ad": "14ad" in guide_text.lower(),
                },
                "internal_prompt_path": root_prompt,
            })
            print("DRIVE_FILE_2_ZIP_CRC=" + ("PASS" if bad is None else "FAIL"))
            print("DRIVE_FILE_2_MEMBER_COUNT=" + str(len(names)))
            print("DRIVE_FILE_2_REQUIRED_FILES=" + ("PASS" if all(required_ok.values()) else "FAIL"))
            print("DRIVE_FILE_2_VERSION_49= " + ("PASS" if package_ok else "FAIL"))
    except Exception as exc:
        package_details["error"] = type(exc).__name__ + ":" + str(exc)
        print("DRIVE_FILE_2_ZIP=FAIL")
else:
    print("DRIVE_FILE_2_ZIP=UNAVAILABLE")

manifest = {
    "schema_version": "sarguardian-v49-prompt-and-package-retrieval/1.0",
    "prompt_file": records[0],
    "package_file": records[1],
    "prompt_valid_text_v49": prompt_ok,
    "package_valid_v49_zip": package_ok,
    "package_details": package_details,
    "both_inputs_verified": prompt_ok and package_ok,
}
(OUT / "v49-transfer-manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
print("BOTH_INPUTS_VERIFIED=" + ("PASS" if manifest["both_inputs_verified"] else "FAIL"))
if not manifest["both_inputs_verified"]:
    raise SystemExit("PROMPT_AND_PACKAGE_NOT_BOTH_VERIFIED")
