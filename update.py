"""Weekly flyer update -> deals.json + data.json (APIFY_TOKEN required)."""
import json, os, datetime, urllib.request

POSTAL = "H2X1Y6"  # change to your Montreal postal code
# order matters: the app stores the position of each shop
SHOPS = ["Walmart", "Super C", "Costco", "Marché Atlas", "Supermarché Épilys",
         "Dollarama", "IGA", "Uniprix", "Pharmaprix", "Jean Coutu",
         "Intermarché Lagoria", "Maxi", "Metro", "Adonis", "Tigre Géant"]
ALIAS = {"Uniprix Sante": "Uniprix", "Giant Tiger": "Tigre Géant",
         "Marché Adonis": "Adonis"}
ASK = ["Walmart", "Super C", "Costco", "IGA", "Maxi", "Metro", "Uniprix",
       "Pharmaprix", "Jean Coutu", "Dollarama", "Adonis", "Giant Tiger", "Tigre Géant"]
URL = ("https://api.apify.com/v2/acts/scrapersdelight~flipp-flyer-digest/"
       "run-sync-get-dataset-items")

def flyers():
    body = json.dumps({"postalCode": POSTAL, "locale": "en-ca",
                       "merchants": ASK, "maxMerchants": 15,
                       "categories": ["Groceries", "Pharmacy"]}).encode()
    req = urllib.request.Request(URL, body, {
        "Content-Type": "application/json",
        "Authorization": "Bearer " + os.environ["APIFY_TOKEN"]})
    with urllib.request.urlopen(req, timeout=290) as r:
        return json.load(r)

def https(u):
    return (u or "").replace("http://", "https://")

def build(rows, updated):
    seen, items, fly = set(), [], {}
    for x in rows:
        name = ALIAS.get(x["merchant"], x["merchant"])
        if name not in SHOPS or not x.get("name"):
            continue
        shop = SHOPS.index(name)
        fly.setdefault(x["flyerId"], [shop, https(x.get("flyerThumbnailUrl")),
                       x["flyerValidFrom"][:10], x["flyerValidTo"][:10]])
        price, img = x.get("price"), https(x.get("imageUrl"))
        if price is None and not img:
            continue
        key = (shop, x["name"], price, img if price is None else "")
        if key in seen:
            continue
        seen.add(key)
        d = x.get("discount")
        regular = round(price / (1 - d / 100), 2) if price and d and 0 < d < 90 else None
        items.append([shop, x["name"], price, x["validTo"][:10], img, regular,
                      int(bool(x.get("isMultiProductBundle"))), x["validFrom"][:10]])
    return {"up": updated, "S": SHOPS, "REAL": items, "FLY": list(fly.values())}

def save(path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))

if __name__ == "__main__":
    rows = flyers()
    today = datetime.date.today().isoformat()
    data = build(rows, today)
    if not data["REAL"]:
        raise SystemExit("No results; keeping the previous files")
    save("deals.json", {"updated": today, "flyers": rows})
    save("data.json", data)
    print(len(data["REAL"]), "products saved")
