"""Access probe for docs/m38-tasmanian-lidar.md, to run where the
Tasmanian, Geoscience Australia and TERN hosts are reachable (the cloud
sessions that wrote m38 could not reach them).

Each step prints what it found; nothing is written except under --out.

1. LIST public folder: list the LiDAR project reports and check that
   listdata.thelist.tas.gov.au answers HTTP range requests.
2. Elvis catalogue: ask the (undocumented) downloadables endpoint for a
   small polygon over Hobart and print every point cloud file it lists,
   with size and URL. If the plain request is refused, say so and stop:
   the web app's emailed order is then the supported route.
3. For the first listed LAZ URL: HEAD it, report Accept-Ranges and any
   requester-pays refusal, and if readable run `pdal info --metadata`
   on it through /vsicurl/-style streaming (PDAL readers.las reads
   http URLs).
4. TERN Warra 2023 terrestrial scans: list the COPC files and run
   `pdal info` with readers.copc on one, which reads only the header
   and hierarchy by range.
5. With --convert, translate the LAZ from step 3 to COPC with
   writers.copc and report the size of both.

PDAL is used when `pdal` is on PATH. Without it, headers are read with
laspy (lazrs backend) by HTTP range requests, and step 5 prints the PDAL
container command instead of running it. So a uv environment is enough:

    uv venv --system-site-packages m38 && uv pip install --python m38/bin/python "laspy[lazrs]" requests
    m38/bin/python scripts/m38_probe.py --out /tmp/m38

or, in an image that already has a uv venv (gdal-r-ci's /opt/gdal-py):

    uv pip install --python /opt/gdal-py/bin/python "laspy[lazrs]" requests

TERN's data host answers 401 without an API key: create one at
account.tern.org.au and export TERN_API_KEY (sent as X-Api-Key, to
tern.org.au hosts only).
"""

import argparse
import io
import json
import os
import re
import shutil
import subprocess
import urllib.error
import urllib.parse
import urllib.request

LIST_REPORTS = "https://listdata.thelist.tas.gov.au/public/outgoing/LiDAR/LiDAR_Project_Reports/"
ELVIS = "https://api.elevation.fsdf.org.au/elevation/downloadables"
HOBART = "POLYGON((147.30 -42.90,147.34 -42.90,147.34 -42.87,147.30 -42.87,147.30 -42.90))"
WARRA = "https://data.tern.org.au/EcosystemProcesses/supersites/Terrestrial_LiDAR/Warra/20230512/"


UA = {"User-Agent": "m38-probe/0.2 (lidar access survey)"}


def auth(url):
    """TERN's data host wants an API key (account.tern.org.au, "Create API
    key"); pass it as TERN_API_KEY. Sent only to tern.org.au hosts."""
    key = os.environ.get("TERN_API_KEY")
    if key and urllib.parse.urlparse(url).hostname.endswith("tern.org.au"):
        return {"X-Api-Key": key}
    return {}


def get(url, method="GET", headers=None):
    req = urllib.request.Request(url, method=method, headers={**UA, **auth(url), **(headers or {})})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.status, dict(r.headers), r.read() if method == "GET" else b""
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers), e.read()


def ranged(url):
    code, hdr, body = get(url, headers={"Range": "bytes=0-99"})
    return code, hdr.get("Accept-Ranges"), len(body)


def links(html, suffix):
    return sorted(set(re.findall(r'href="([^"]+%s)"' % re.escape(suffix), html, re.I)))


PDAL_IMAGE = "docker://pdal/pdal:latest"


def pdal_info(url, reader):
    if shutil.which("pdal"):
        out = subprocess.run(["pdal", "info", "--metadata", "--driver", "readers.%s" % reader, url],
                             capture_output=True, text=True)
        if out.returncode:
            return "pdal failed: " + out.stderr.strip()[:300]
        md = json.loads(out.stdout)["metadata"]
        keep = ("count", "minor_version", "dataformat_id", "scale_x", "minx", "maxx", "miny", "maxy", "copc")
        info = {k: md.get(k) for k in keep}
        info["srs"] = (md.get("srs") or {}).get("horizontal", "")[:80]
        return info
    return laspy_info(url, reader)


def laspy_info(url, reader):
    """Header facts with laspy from the first MB, fetched by one range read
    (with the TERN key where needed). COPC is recognised by its info VLR."""
    import laspy

    code, _, body = get(url, headers={"Range": "bytes=0-1048575"})
    if code not in (200, 206):
        return "HTTP %d%s" % (code, " (set TERN_API_KEY)" if code == 401 and "tern.org.au" in url else "")
    h = laspy.LasHeader.read_from(io.BytesIO(body))
    wkt = [v for v in h.vlrs if getattr(v, "record_id", None) == 2112]
    copc = any(getattr(v, "user_id", "") == "copc" for v in h.vlrs)
    return dict(count=h.point_count, version=str(h.version), dataformat_id=h.point_format.id,
                scale_x=float(h.scales[0]), minx=float(h.mins[0]), maxx=float(h.maxs[0]),
                miny=float(h.mins[1]), maxy=float(h.maxs[1]),
                srs=(wkt[0].string[:80] if wkt else ""), copc=copc)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="m38-probe")
    ap.add_argument("--convert", action="store_true")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)

    print("1. LIST project reports")
    code, _, body = get(LIST_REPORTS)
    pdfs = links(body.decode("utf-8", "replace"), ".pdf") if code == 200 else []
    print("  status", code, "reports", len(pdfs))
    if pdfs:
        print("  range read of first report:", ranged(urllib.parse.urljoin(LIST_REPORTS, pdfs[0])))

    print("2. Elvis downloadables over Hobart")
    code, _, body = get(ELVIS + "?polygon=" + urllib.parse.quote(HOBART))
    print("  status", code)
    files = []
    if code == 200:
        data = json.loads(body)
        with open(os.path.join(a.out, "elvis-hobart.json"), "wb") as f:
            f.write(body)
        for src in data.get("available_data", []):
            for product, res in (src.get("downloadables") or {}).items():
                if product != "Point Clouds":
                    continue
                for group in (res or {}).values():
                    for f in group or []:
                        files.append((src.get("source"), f.get("file_name"), f.get("file_size"), f.get("file_url")))
        for row in files:
            print("  ", row)
    else:
        print("  refused; the emailed order from elevation.fsdf.org.au is the route")

    if files:
        url = files[0][3]
        print("3. first LAZ:", url)
        code, hdr, _ = get(url, method="HEAD")
        print("  HEAD", code, "Accept-Ranges", hdr.get("Accept-Ranges"), "x-amz-request-charged",
              hdr.get("x-amz-request-charged"))
        if code == 200:
            print("  ", pdal_info(url, "las"))
            if a.convert:
                laz = os.path.join(a.out, os.path.basename(urllib.parse.urlparse(url).path))
                copc = laz.replace(".laz", ".copc.laz")
                urllib.request.urlretrieve(url, laz)
                cmd = ["pdal", "translate", laz, copc, "--writer", "copc"]
                if not shutil.which("pdal"):
                    if shutil.which("apptainer"):
                        cmd = ["apptainer", "exec", PDAL_IMAGE] + cmd
                    else:
                        print("  no pdal or apptainer; run:", " ".join(cmd))
                        return
                subprocess.run(cmd, check=True)
                print("  LAZ", os.path.getsize(laz), "bytes; COPC", os.path.getsize(copc), "bytes")

    print("4. TERN Warra 2023 terrestrial COPC")
    copcs = find(WARRA, ".copc.laz", depth=4)
    print("  copc files", len(copcs))
    for u in copcs[:5]:
        print("  ", u)
    if copcs:
        print("  range read:", ranged(copcs[0]))
        print("  ", pdal_info(copcs[0], "copc"))


def find(root, suffix, depth):
    """Walk an HTTP directory listing below root, staying under root."""
    out, todo, seen = [], [(root, 0)], set()
    while todo:
        url, d = todo.pop(0)
        if url in seen:
            continue
        seen.add(url)
        code, _, body = get(url)
        if code != 200:
            print("  ", code, url)
            continue
        html = body.decode("utf-8", "replace")
        for href in re.findall(r'href="([^"?#]+)"', html):
            full = urllib.parse.urljoin(url, href)
            if not full.startswith(root) or full == url:
                continue
            if full.lower().endswith(suffix):
                out.append(full)
            elif full.endswith("/") and d < depth:
                todo.append((full, d + 1))
        if len(out) >= 20:
            break
    return sorted(set(out))

if __name__ == "__main__":
    main()
