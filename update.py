"""Weekly flyer update -> deals.json (APIFY_TOKEN required)."""
import csv, json, os, datetime, urllib.request

POSTAL = "H2X1Y6"  # change to your Montreal postal code
STORES = ["Walmart", "Super C", "Costco", "IGA", "Maxi", "Metro",
          "Uniprix", "Pharmaprix", "Jean Coutu", "Dollarama"]
URL = ("https://api.apify.com/v2/acts/scrapersdelight~flipp-flyer-digest/"
       "run-sync-get-dataset-items")

def flyers():
    body = json.dumps({"postalCode": POSTAL, "locale": "en-ca",
                       "merchants": STORES, "maxMerchants": 15,
                       "categories": ["Groceries", "Pharmacy"]}).encode()
    req = urllib.request.Request(URL, body, {
        "Content-Type": "application/json",
        "Authorization": "Bearer " + os.environ["APIFY_TOKEN"]})
    with urllib.request.urlopen(req, timeout=290) as r:
        return json.load(r)

def manual():
    # Atlas, Epilys, Lagoria: typed by hand from their posts
    with open("manual.csv", encoding="utf-8") as f:
        return list(csv.DictReader(f))

items = flyers()
if not items:
    raise SystemExit("No results; keeping the previous deals.json")
with open("deals.json", "w", encoding="utf-8") as f:
    json.dump({"updated": datetime.date.today().isoformat(),
               "flyers": items, "manual": manual()}, f, ensure_ascii=False, indent=1)
print(len(items), "items saved")
