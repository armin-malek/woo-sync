#!/usr/bin/env python3
"""
Phase 4 - product assignment cleanup for WooCommerce Site 1.

Goal (new_plan.md section 5):
  * one primary category per product,
  * no ancestor/duplicate assignments,
  * no product left without a category.

Primary category is chosen from the product's own name (evidence) and its current
categories. No description-based guessing: products whose evidence is missing are
flagged instead of silently invented.

Usage:
    python categories/apply_phase4.py --dry-run
    python categories/apply_phase4.py --apply
"""
import argparse
import csv
import json
import sys
import uuid
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import unquote

CATEGORIES_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = CATEGORIES_DIR.parent
sys.path.insert(0, str(PROJECT_ROOT))

from woocommerce_client import WooCommerceClient  # noqa: E402

# keyword rules, checked in order (first match wins)
RULES = [
    ("کورن فلکس", 618, "corn flakes"),
    ("نوتلا", 485, "Nutella / breakfast spread"),
    ("شکلات صبحانه", 485, "breakfast chocolate spread"),
    ("کرم بیسکوییت", 485, "biscuit cream spread"),
    ("کرم بیسکویت", 485, "biscuit cream spread"),
    ("کرم کاکائو", 485, "cocoa spread"),
    ("سریال بار", 671, "cereal bar"),
    ("غلات بار", 671, "cereal bar"),
    ("شکلات بار", 671, "cereal bar"),
    ("پوره", 595, "baby puree"),
    ("ثعلب", 639, "sahlab drink"),
    ("هات چاکلت", 639, "hot chocolate drink"),
    ("نوشیدنی قهوه", 639, "coffee drink"),
    ("انرژی زا", 639, "energy drink"),
    ("لایمون", 639, "lemonade"),
    ("ماء الشعیر", 639, "malt drink"),
    ("آب شلغم", 639, "turnip juice"),
    ("شیرعسل", 639, "milk-honey drink"),
    ("قهوه فوری", 611, "instant coffee"),
    ("نسکافه", 611, "instant coffee"),
    ("کاپوچینو", 611, "cappuccino"),
    ("اسپرسو", 611, "espresso"),
    ("چای", 573, "tea"),
    ("پاستیل", 561, "gummy candy"),
    ("آدامس", 542, "chewing gum"),
    ("بیسکویت", 559, "biscuit"),
    ("بیسکوییت", 559, "biscuit"),
    ("بیسکولاتا", 559, "biscuit"),
    ("ویفر", 559, "wafer"),
    ("کوکی", 559, "cookie"),
    ("کیک", 559, "cake"),
    ("شکلات تلخ", 667, "dark chocolate"),
    ("آبنبات", 601, "candy"),
    ("تافی", 601, "toffee"),
    ("تخم مرغ شانسی", 601, "chocolate egg"),
    ("شکلات", 601, "chocolate"),
    ("معجون", 631, "herbal paste"),
    ("روغن", 585, "edible oil"),
    ("کمپوت", 616, "compote"),
    ("عصاره", 617, "cooking essence"),
    ("بکینگ پودر", 617, "baking powder"),
    ("وانیل", 617, "vanilla"),
    ("خمیر مایه", 617, "yeast"),
    ("خمیرمایه", 617, "yeast"),
    ("ماکارونی", 626, "pasta"),
    ("اسپاگتی", 626, "pasta"),
    ("نودل", 626, "noodle"),
    ("سس", 672, "sauce"),
    ("فلفل", 544, "spice"),
    ("ادویه", 544, "spice"),
    ("پوشک", 567, "diaper"),
    ("ژل ماشین ظرف", 590, "dishwasher gel"),
    ("کرم مرطوب", 614, "moisturizer"),
    ("آبرسان", 540, "moisturizer"),
    ("ضد تعریق", 607, "deodorant"),
    ("مام صابونی", 607, "deodorant soap"),
    ("خود تراش", 570, "razor"),
    ("تیغ", 570, "razor"),
    ("نوار بهداشتی", 638, "sanitary pad"),
    ("نوشابه", 639, "soft drink"),
    ("قهوه", 611, "coffee"),
]

# tie-break preference when several categories survive and no keyword rule matched
PREFERENCE = [601, 559, 671, 611, 639, 595, 618, 485, 585, 626, 544, 672, 631,
              616, 617, 573, 561, 542, 590, 614, 540, 607, 570, 638, 567]

FLAG_IDS = {3357}  # virtual wallet product


class Abort(Exception):
    pass


class Phase4:
    def __init__(self, client, apply):
        self.c = client
        self.apply = apply
        self.log = []
        self.ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")

    def request(self, method, endpoint, data=None, params=None):
        kwargs = {}
        if data is not None:
            kwargs["data"] = data
        if params is not None:
            kwargs["params"] = params
        resp = getattr(self.c.api, method)(endpoint, **kwargs)
        self.log.append({"method": method.upper(), "endpoint": endpoint, "data": data,
                         "status": resp.status_code, "response": resp.text[:400]})
        if resp.status_code not in (200, 201):
            raise Abort(f"{method.upper()} {endpoint} -> {resp.status_code} {resp.text[:300]}")
        return resp

    def fetch(self, endpoint, extra=None):
        out, page = [], 1
        while True:
            params = {"per_page": 100, "page": page, "orderby": "id", "order": "asc",
                      "_cb": uuid.uuid4().hex}
            if extra:
                params.update(extra)
            batch = self.request("get", endpoint, params=params).json()
            if not batch:
                break
            out.extend(batch)
            if len(batch) < 100:
                break
            page += 1
        return out

    # ------------------------------------------------------------------
    @staticmethod
    def classify(product, by_id, depth_of):
        cids = [c["id"] for c in product["categories"]]
        name = product["name"]

        if product["id"] in FLAG_IDS:
            return 15, "virtual/non-catalog product; kept in system default"

        for keyword, cat_id, label in RULES:
            if keyword in name:
                if cat_id not in by_id:
                    raise Abort(f"Rule target {cat_id} missing for {product['id']}")
                return cat_id, f"name rule: {label}"

        if not cids:
            raise Abort(f"Product {product['id']} already has no category")

        for cid in PREFERENCE:
            if cid in cids:
                return cid, "most specific existing category"

        deepest = max(cids, key=lambda i: (depth_of[i], -i))
        return deepest, "deepest existing category"

    def build_audit(self, prods, by_id, depth_of):
        rows, desired = [], {}
        for p in prods:
            current = [c["id"] for c in p["categories"]]
            primary, reason = self.classify(p, by_id, depth_of)
            desired[p["id"]] = primary
            removed = [c for c in current if c != primary]
            flagged = ""
            if p["id"] in FLAG_IDS:
                flagged = "virtual product - no shopping category"
            elif p["id"] == 5358:
                flagged = "classified from name only (no description/attributes)"
            rows.append({
                "product_id": p["id"],
                "product_name": p["name"],
                "current_categories": " | ".join(f"{c['id']}:{c['name']}" for c in p["categories"]),
                "primary_id": primary,
                "primary_name": by_id[primary]["name"],
                "secondary_kept": "",
                "removed_categories": " | ".join(
                    f"{cid}:{by_id[cid]['name']}" for cid in removed),
                "removed_count": len(removed),
                "reason": reason,
                "flag": flagged,
            })
        return rows, desired

    # ------------------------------------------------------------------
    def run(self):
        cats = self.fetch("products/categories")
        prods = self.fetch("products", {"status": "any"})
        if len(prods) != 163:
            raise Abort(f"Expected 163 products, found {len(prods)}")

        by_id = {c["id"]: c for c in cats}

        def depth_of(cid):
            d, cur = 1, cid
            while by_id[cur]["parent"]:
                d += 1
                cur = by_id[cur]["parent"]
            return d

        rows, desired = self.build_audit(prods, by_id, depth_of)
        changed = [p for p in prods if [c["id"] for c in p["categories"]] != [desired[p["id"]]]]
        empty = [p["id"] for p in prods if not p["categories"]]

        print(f"products: {len(prods)} | categories: {len(cats)}")
        print(f"will update: {len(changed)} | already single/correct: {len(prods) - len(changed)}")
        print(f"products without a category: {len(empty)}")
        dist = Counter(desired.values())
        print("\nprimary distribution (top):")
        for cid, n in dist.most_common(15):
            print(f"  {cid} {by_id[cid]['name']}: {n}")

        flagged = [r for r in rows if r["flag"]]
        print(f"\nflagged: {len(flagged)}")
        for r in flagged:
            print(f"  {r['product_id']} {r['product_name'][:50]} -> {r['primary_id']} {r['primary_name']} ({r['flag']})")

        self.write_audit(rows)
        print(f"\naudit: {CATEGORIES_DIR / 'phase4_product_audit.csv'}")

        if not self.apply:
            print("\nDRY RUN - no writes")
            for p in changed[:15]:
                print(f"  {p['id']}: [{[c['id'] for c in p['categories']]}] -> {desired[p['id']]}")
            return

        self.apply_changes(prods, desired, by_id, rows)

    def write_audit(self, rows):
        path = CATEGORIES_DIR / "phase4_product_audit.csv"
        with open(path, "w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            w.writeheader()
            w.writerows(rows)

    def apply_changes(self, prods, desired, by_id, rows):
        backup = CATEGORIES_DIR / f"backup_products_phase4_{self.ts}.json"
        backup.write_text(json.dumps(prods, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"backup: {backup}")

        for p in prods:
            target = desired[p["id"]]
            if [c["id"] for c in p["categories"]] == [target]:
                continue
            self.request("put", f"products/{p['id']}",
                         data={"categories": [{"id": target}]})

        after = self.fetch("products", {"status": "any"})
        problems = []
        if len(after) != 163:
            problems.append(f"product count {len(after)}")
        for p in after:
            cids = [c["id"] for c in p.get("categories", [])]
            if len(cids) != 1:
                problems.append(f"product {p['id']} has {len(cids)} categories")
            elif cids[0] != desired[p["id"]]:
                problems.append(f"product {p['id']} primary {cids[0]} != {desired[p['id']]}")
            elif cids[0] not in by_id:
                problems.append(f"product {p['id']} unknown category")
        if problems:
            raise Abort("verification failed: " + "; ".join(problems[:10]))

        cats_after = self.fetch("products/categories")
        (CATEGORIES_DIR / f"site_1_products_after_phase4_{self.ts}.json").write_text(
            json.dumps(after, ensure_ascii=False, indent=2), encoding="utf-8")
        (CATEGORIES_DIR / f"site_1_categories_after_phase4_{self.ts}.json").write_text(
            json.dumps(cats_after, ensure_ascii=False, indent=2), encoding="utf-8")
        (CATEGORIES_DIR / f"phase4_apply_log_{self.ts}.json").write_text(
            json.dumps(self.log, ensure_ascii=False, indent=2), encoding="utf-8")

        # refresh the working export (counts changed)
        (CATEGORIES_DIR / "site_1_categories.json").write_text(
            json.dumps(cats_after, ensure_ascii=False, indent=2), encoding="utf-8")

        print(f"\nverification passed: {len(after)} products, each with exactly 1 category")
        print(f"artifacts saved with suffix {self.ts}")


def main():
    parser = argparse.ArgumentParser()
    g = parser.add_mutually_exclusive_group()
    g.add_argument("--dry-run", action="store_true")
    g.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    if not args.dry_run and not args.apply:
        parser.error("choose --dry-run or --apply")

    client = WooCommerceClient(1)
    if not client.test_connection():
        print("Cannot reach Site 1")
        return 1

    r = Phase4(client, apply=args.apply)
    try:
        r.run()
    except Abort as e:
        print(f"\nABORTED: {e}")
        if r.log:
            p = CATEGORIES_DIR / f"phase4_log_aborted_{r.ts}.json"
            p.write_text(json.dumps(r.log, ensure_ascii=False, indent=2), encoding="utf-8")
            print(f"log: {p}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
