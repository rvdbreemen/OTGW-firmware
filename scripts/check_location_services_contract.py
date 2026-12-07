#!/usr/bin/env python3
"""Manual contract check for the two third-party services the web UI calls for the location (TASK-3227, ADR-318).

Not part of run_tests.py: it talks to the real services. It reads the two URLs from data/v2.js (LOC_GEO_URL, LOC_SEARCH_URL), so it follows
the code, and checks the shape that v2.js relies on (locGeo(), locSearch()):

  GeoJS      200 JSON, latitude and longitude parse as numbers (number or numeric string), accuracy is a number, country_code is 2 letters,
             Access-Control-Allow-Origin allows a page on a private LAN origin
  Open-Meteo 200 JSON, "results" is a list of objects with numeric latitude and longitude and a name for "3811" + NL; "results" is absent
             (not an empty list, not an error) for a query that matches nothing; the same CORS header

The script prints only booleans, key names and counts. It never prints the coordinates, the place or the public address that the
services answered with. It sends no cookie and no Referer, like the browser code (credentials omit, referrerPolicy no-referrer); it sends
an Origin header of a typical LAN page because that is what the browser adds.

Run: python scripts/check_location_services_contract.py        (exit 0 = contract holds, 1 = a check failed, 2 = network problem)
"""
import json
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

V2_JS = Path(__file__).resolve().parent.parent / "src" / "OTGW-firmware" / "data" / "v2.js"
LAN_ORIGIN = "http://192.168.1.50"
TIMEOUT_S = 6   # LOC_TIMEOUT_MS in v2.js


def const(name):
    m = re.search(r"var " + name + r" = '([^']+)'", V2_JS.read_text(encoding="utf-8"))
    if not m:
        raise SystemExit("cannot find " + name + " in " + str(V2_JS))
    return m.group(1)


def get(url):
    req = urllib.request.Request(url, headers={"Origin": LAN_ORIGIN, "Accept": "application/json", "User-Agent": "otgw-contract-check"})
    with urllib.request.urlopen(req, timeout=TIMEOUT_S) as r:
        return r.status, {k.lower(): v for k, v in r.getheaders()}, r.read()


def num(v):   # locNum() in v2.js
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v if v is not None else "").strip().replace(",", ".")
    return float(s) if re.fullmatch(r"-?\d+(\.\d+)?", s) else None


results = []


def check(name, ok, detail=""):
    results.append(ok)
    print(("PASS  " if ok else "FAIL  ") + name + (("  (" + detail + ")") if detail else ""))


def cors_ok(h):
    v = h.get("access-control-allow-origin", "")
    return v == "*" or v == LAN_ORIGIN


def main():
    geo_url, search_url = const("LOC_GEO_URL"), const("LOC_SEARCH_URL")
    print("GeoJS URL     " + geo_url)
    print("Open-Meteo URL " + search_url)
    try:
        st, h, body = get(geo_url)
        j = json.loads(body)
        check("geojs: HTTP 200", st == 200, str(st))
        check("geojs: CORS header allows a LAN page", cors_ok(h), "access-control-allow-origin=" + h.get("access-control-allow-origin", "<missing>"))
        check("geojs: latitude and longitude parse as numbers", num(j.get("latitude")) is not None and num(j.get("longitude")) is not None)
        check("geojs: the answer is not 0,0", not (num(j.get("latitude")) == 0 and num(j.get("longitude")) == 0))
        check("geojs: accuracy parses as a number", num(j.get("accuracy")) is not None, "type " + type(j.get("accuracy")).__name__)
        check("geojs: country_code is two letters", bool(re.fullmatch(r"[A-Za-z]{2}", str(j.get("country_code", "")))))
        check("geojs: the keys v2.js reads exist (city or region, country)", ("city" in j or "region" in j) and "country" in j,
              "keys: " + ",".join(sorted(k for k in j if k in ("city", "region", "country", "country_code", "accuracy", "latitude", "longitude"))))

        q = search_url + "?name=3811&count=8&language=en&format=json&countryCode=NL"
        st, h, body = get(q)
        j = json.loads(body)
        rs = j.get("results")
        check("open-meteo 3811+NL: HTTP 200", st == 200, str(st))
        check("open-meteo: CORS header allows a LAN page", cors_ok(h), "access-control-allow-origin=" + h.get("access-control-allow-origin", "<missing>"))
        check("open-meteo 3811+NL: results is a non-empty list, at most 8", isinstance(rs, list) and 0 < len(rs) <= 8, "n=" + str(len(rs) if isinstance(rs, list) else rs))
        check("open-meteo: every result has numeric latitude and longitude and a name",
              isinstance(rs, list) and all(num(r.get("latitude")) is not None and num(r.get("longitude")) is not None and r.get("name") for r in rs))

        q = search_url + "?name=zzzzqqqqxxxx&count=8&language=en&format=json"
        st, h, body = get(q)
        j = json.loads(body)
        check("open-meteo no match: HTTP 200 and the key 'results' is absent", st == 200 and "results" not in j, "keys: " + ",".join(sorted(j)))
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        print("NETWORK  " + type(e).__name__ + ": " + str(e)[:120])
        return 2
    except ValueError as e:
        check("answer is JSON", False, type(e).__name__)
    ok = all(results) and bool(results)
    print("\n" + ("CONTRACT HOLDS" if ok else "CONTRACT BROKEN") + "  (%d of %d checks)" % (sum(results), len(results)))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
