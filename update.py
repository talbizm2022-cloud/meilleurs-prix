"""Weekly flyer update -> deals.json + data.json (APIFY_TOKEN required).
"python update.py --embed FILE" rebuilds the data inside the app, free of charge."""
import base64, csv, json, mimetypes, os, re, sys, datetime, urllib.request

POSTAL = "H2X1Y6"  # change to your Montreal postal code
# order matters: the app stores the position of each shop
SHOPS = ["Walmart", "Super C", "Costco", "Marché Atlas", "Supermarché Épilys",
         "Dollarama", "IGA", "Uniprix", "Pharmaprix", "Jean Coutu",
         "Intermarché Lagoria", "Maxi", "Metro", "Adonis", "Tigre Géant",
         "Sami Fruits"]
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

def picture(value):
    """manual.csv image: a web link, or a photo file uploaded next to this script"""
    value = (value or "").strip()
    if value.startswith("http"):
        return https(value)
    if value and os.path.isfile(value) and os.path.getsize(value) < 600_000:
        kind = mimetypes.guess_type(value)[0] or "image/jpeg"
        with open(value, "rb") as f:
            return "data:%s;base64,%s" % (kind, base64.b64encode(f.read()).decode())
    return ""

def number(value):
    try:
        return float((value or "").replace("$", "").replace(",", ".").strip())
    except ValueError:
        return None

def manual(shops, path="manual.csv"):
    """offers typed by hand: store,name,price,regular,from,to,image"""
    items = []
    if not os.path.isfile(path):
        return items
    with open(path, encoding="utf-8-sig") as f:
        for x in csv.DictReader(f):
            store, name = (x.get("store") or "").strip(), (x.get("name") or "").strip()
            price, end = number(x.get("price")), (x.get("to") or "").strip()
            start = (x.get("from") or "").strip()
            # an offer without a valid end date would never disappear
            if not (store and name and price and re.fullmatch(r"\d{4}-\d\d-\d\d", end)):
                continue
            # "sami fruits" and "Sami Fruits" are the same shop
            store = next((s for s in shops if s.casefold() == store.casefold()), store)
            if store not in shops:
                shops.append(store)
            regular = number(x.get("regular"))
            items.append([shops.index(store), name, price, end, picture(x.get("image")),
                          regular if regular and regular > price else None, 0,
                          start if re.fullmatch(r"\d{4}-\d\d-\d\d", start) else ""])
    return items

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
        # 50% or more usually means two different units were compared (100 g vs lb)
        doubtful = int(bool(d and d >= 50))
        regular = round(price / (1 - d / 100), 2) if price and d and 0 < d < 50 else None
        items.append([shop, x["name"], price, x["validTo"][:10], img, regular,
                      int(bool(x.get("isMultiProductBundle"))), x["validFrom"][:10], doubtful])
    shops = list(SHOPS)
    items += manual(shops)
    stamp = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
    return {"up": updated, "stamp": stamp, "S": shops, "REAL": items,
            "FLY": list(fly.values())}

def save(path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))

def embed(path):
    with open("deals.json", encoding="utf-8") as f:
        deals = json.load(f)
    data = build(deals["flyers"], deals["updated"])
    text = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    with open(path, encoding="utf-8") as f:
        page = f.read()
    page, count = re.subn(r"/\*D\*/.*?/\*E\*/", lambda m: "/*D*/" + text + "/*E*/", page,
                          count=1, flags=re.S)
    if count != 1:
        raise SystemExit("index.html has no data marker")
    with open(path, "w", encoding="utf-8") as f:
        f.write(page)
    print(len(data["REAL"]), "offers placed in the app")

if __name__ == "__main__":
    if sys.argv[1:2] == ["--embed"]:
        embed(sys.argv[2])
        raise SystemExit(0)
    rows = flyers()
    today = datetime.date.today().isoformat()
    data = build(rows, today)
    if not data["REAL"]:
        raise SystemExit("No results; keeping the previous files")
    save("deals.json", {"updated": today, "flyers": rows})
    save("data.json", data)
    print(len(data["REAL"]), "products saved")
