#!/usr/bin/env python3
"""
Apply categories/new_plan.md to WooCommerce Site 1.

Safety rules:
  * Every delete/merge source is checked: no product may lose its last category.
  * Destinations are assigned before sources are removed.
  * Any unexpected API response aborts the run (no partial silent failures).
  * Every request/response is logged to categories/apply_log_<ts>.json.

Usage:
    python categories/apply_new_plan.py --dry-run
    python categories/apply_new_plan.py --apply
"""
import argparse
import json
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import unquote

CATEGORIES_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = CATEGORIES_DIR.parent
sys.path.insert(0, str(PROJECT_ROOT))

from woocommerce_client import WooCommerceClient  # noqa: E402

NEW_BREAKFAST = "NEW_BREAKFAST"
NEW_PERSONAL = "NEW_PERSONAL"
PER_PAGE = 100

NEW_CATEGORIES = {
    NEW_BREAKFAST: {"name": "صبحانه", "slug": "صبحانه", "parent": 541},
    NEW_PERSONAL: {"name": "بهداشت شخصی", "slug": "بهداشت-شخصی", "parent": 550},
}

RENAMES = {
    671: "بار و تنقلات مغذی",
    644: "قهوه فوری",
    559: "بیسکویت، کیک و ویفر",
    585: "روغن خوراکی",
    672: "سس",
    617: "مواد اولیه آشپزی",
    616: "کنسرو و کمپوت",
    609: "غذای کودک",
    608: "کرم ضدآفتاب",
    539: "مراقبت صورت",
    547: "لوازم استحمام",
    579: "دهانشویه",
    586: "بهداشت زناشویی",
    553: "نظافت خانه",
    594: "مایع لباسشویی",
    563: "لکه‌بر سطوح",
}

SLUGS = {
    538: "مراقبت-پوست",
    539: "مراقبت-صورت",
    585: "روغن-خوراکی",
    594: "مایع-لباسشویی",
    616: "کنسرو-و-کمپوت",
    617: "مواد-اولیه-آشپزی",
    627: "مایع-دستشویی",
    632: "مکمل-ظرفشویی",
    644: "قهوه-فوری",
    672: "سس",
}

PARENTS = {
    415: NEW_BREAKFAST,
    418: NEW_BREAKFAST,
    455: NEW_BREAKFAST,
    472: NEW_BREAKFAST,
    485: NEW_BREAKFAST,
    618: NEW_BREAKFAST,
    595: 609,
    670: 611,
    612: 611,
    644: 611,
    543: 539,
    608: 539,
    600: 545,
    637: 545,
    567: 556,
    586: 550,
    609: 555,
    616: 541,
    617: 541,
    626: 541,
    631: 541,
    672: 541,
    667: 601,
    671: 568,
    627: NEW_PERSONAL,
    562: 553,
    604: 562,
    622: 562,
}

MERGES = {560: 559, 648: 485, 647: 544, 587: 585, 625: 626, 651: 614, 572: 562, 649: 589}

DELETES = {655, 669, 558, 557, 577, 578, 548, 549, 574, 575, 629, 628}

# product_id -> (categories to remove, categories to add)
PRODUCT_MOVES = {
    5428: ({616}, {631}),
    6177: ({616}, {631}),
    6179: ({616}, {631}),
    5378: ({616}, {585}),
    5380: ({616}, {585}),
    5442: ({616}, {585}),
    5444: ({616, 587}, {585}),
    5484: ({616, 625}, {626}),
    5315: ({616}, {617}),
    5414: ({616}, {617}),
    5416: ({616}, {617}),
    5418: ({616}, {617}),
    5422: ({616}, {617}),
    5358: ({616}, set()),  # شیرعسل: no reliable leaf evidence; stays in 541, flagged
    6334: ({648}, {485}),
    5458: ({558}, {618}),
    5460: ({558}, {618}),
    5476: ({557}, set()),
    5482: ({557}, set()),
    5488: ({557}, set()),
    5490: ({557}, set()),
}

REMOVED = set(MERGES) | DELETES

# Deletion order: leaves first, parents last.
DELETE_ORDER = [560, 648, 647, 587, 625, 651, 572, 649,
                558, 557, 655, 669, 577, 578,
                549, 574, 575, 629, 548]
assert 628 not in DELETE_ORDER, "628 is deleted early to free the مراقبت-پوست slug"


class Abort(Exception):
    pass


class Runner:
    def __init__(self, client, apply):
        self.c = client
        self.apply = apply
        self.log = []
        self.ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")

    def request(self, method, endpoint, data=None, params=None):
        args = {}
        if data is not None:
            args["data"] = data
        if params is not None:
            args["params"] = params
        resp = getattr(self.c.api, method)(endpoint, **args)
        entry = {
            "method": method.upper(),
            "endpoint": endpoint,
            "data": data,
            "params": params,
            "status": resp.status_code,
            "response": resp.text[:600],
        }
        self.log.append(entry)
        if resp.status_code not in (200, 201):
            raise Abort(f"{method.upper()} {endpoint} failed: {resp.status_code} {resp.text[:400]}")
        return resp

    def fetch_categories(self):
        cats, page = [], 1
        while True:
            r = self.request("get", "products/categories", params={
                "per_page": PER_PAGE, "page": page, "orderby": "id", "order": "asc",
                "_cb": uuid.uuid4().hex,
            })
            batch = r.json()
            if not batch:
                break
            cats.extend(batch)
            if len(batch) < PER_PAGE:
                break
            page += 1
        return cats

    def fetch_products(self):
        prods, page = [], 1
        while True:
            r = self.request("get", "products", params={
                "per_page": PER_PAGE, "page": page, "status": "any", "orderby": "id",
                "order": "asc", "_cb": uuid.uuid4().hex,
            })
            batch = r.json()
            if not batch:
                break
            prods.extend(batch)
            if len(batch) < PER_PAGE:
                break
            page += 1
        return prods

    # ------------------------------------------------------------------
    def run(self):
        cats = self.fetch_categories()
        prods = self.fetch_products()
        if len(prods) != 163:
            raise Abort(f"Expected 163 products, found {len(prods)} - aborting before any change")

        by_id = {x["id"]: x for x in cats}
        slug_of = {x["id"]: unquote(x["slug"]) for x in cats}
        name_of = {x["id"]: x["name"] for x in cats}
        parent_of = {x["id"]: x["parent"] for x in cats}
        pcat = {p["id"]: {cc["id"] for cc in p.get("categories", [])} for p in prods}
        pname = {p["id"]: p["name"] for p in prods}

        if any(not s for s in pcat.values()):
            raise Abort("Some products already have no category - aborting")

        # ---- validate IDs -------------------------------------------------
        missing = [i for i in set(RENAMES) | set(SLUGS) | set(PARENTS) | REMOVED
                   if i not in by_id and i not in (NEW_BREAKFAST, NEW_PERSONAL)]
        if missing:
            raise Abort(f"Plan references missing category IDs: {missing}")

        # ---- simulate product assignments --------------------------------
        desired = {}
        for pid, cids in pcat.items():
            new = (set(cids) - REMOVED)
            rem, add = PRODUCT_MOVES.get(pid, (set(), set()))
            new = (new - rem) | add
            desired[pid] = new

        violations = {pid: sorted(desired[pid]) for pid in desired if not desired[pid]}
        if violations:
            raise Abort(f"Products would be left with no category: {violations}")

        # ---- slug availability -------------------------------------------
        planned_slugs = {cid: s for cid, s in SLUGS.items()}
        planned_slugs.update({k: v["slug"] for k, v in NEW_CATEGORIES.items()})
        taken = {unquote(c["slug"]): c["id"] for c in cats
                 if c["id"] not in REMOVED and c["id"] not in planned_slugs}
        clashes = [(cid, s, taken[s]) for cid, s in planned_slugs.items() if s in taken]
        if clashes:
            raise Abort(f"Slug clashes: {clashes}")

        print(f"Categories now: {len(cats)} | Products: {len(prods)}")
        print(f"Plan: {len(RENAMES)} renames, {len(SLUGS)} slug fixes, {len(PARENTS)} reparents, "
              f"{len(MERGES)} merges, {len(DELETES)} deletes, 2 creates")
        moved = sum(1 for pid in PRODUCT_MOVES if desired[pid] != pcat[pid])
        print(f"Products to reassign: {moved}")
        print(f"Final categories: {len(cats) + 2 - len(REMOVED)} (expected 103)")

        if not self.apply:
            print("\n--- DRY RUN (no writes) ---")
            for cid in sorted(set(RENAMES) | set(SLUGS) | set(PARENTS)):
                change = []
                if cid in RENAMES and RENAMES[cid] != name_of[cid]:
                    change.append(f'name: {name_of[cid]} -> {RENAMES[cid]}')
                if cid in SLUGS and SLUGS[cid] != slug_of[cid]:
                    change.append(f"slug: {slug_of[cid]} -> {SLUGS[cid]}")
                if cid in PARENTS:
                    tgt = PARENTS[cid]
                    tgt_name = NEW_CATEGORIES.get(tgt, {}).get("name") or name_of.get(tgt, tgt)
                    if parent_of[cid] != tgt:
                        change.append(f"parent: {parent_of[cid]} -> {tgt_name}")
                if change:
                    print(f"  {cid} {name_of[cid]}: " + " | ".join(change))
            print("\n  product moves:")
            for pid in sorted(PRODUCT_MOVES):
                rem, add = PRODUCT_MOVES[pid]
                if pcat[pid] != desired[pid]:
                    print(f"    {pid} {pname[pid][:45]}: {sorted(pcat[pid])} -> {sorted(desired[pid])}")
            print("\n  deletes:", DELETE_ORDER)
            return {"dry_run": True, "log": self.log}

        self.execute(by_id, slug_of, name_of, parent_of, pcat, desired, pname)
        return {"dry_run": False, "log": self.log}

    # ------------------------------------------------------------------
    def execute(self, by_id, slug_of, name_of, parent_of, pcat, desired, pname):
        new_ids = {}

        # 1. delete 628 first so its slug frees up
        self.request("delete", "products/categories/628", params={"force": True})
        print("deleted 628 (empty duplicate)")

        # 2. free بهداشت-شخصی from 627
        if SLUGS[627] != slug_of[627]:
            self.request("put", "products/categories/627", data={"slug": SLUGS[627]})
            print("slug fixed: 627 ->", SLUGS[627])

        # 3. create new categories (breakfast before personal is irrelevant)
        for key, spec in NEW_CATEGORIES.items():
            r = self.request("post", "products/categories", data=spec)
            created = r.json()
            if unquote(created["slug"]) != spec["slug"]:
                raise Abort(f"Slug alteration on create: {created['slug']} != {spec['slug']}")
            new_ids[key] = created["id"]
            print(f"created {spec['name']} (id {created['id']})")

        def resolve(target):
            return new_ids[target] if isinstance(target, str) else target

        # 4. all remaining name/slug/parent updates
        for cid in sorted(set(RENAMES) | set(SLUGS) | set(PARENTS)):
            payload = {}
            if cid in RENAMES and RENAMES[cid] != name_of[cid]:
                payload["name"] = RENAMES[cid]
            if cid in SLUGS and SLUGS[cid] != slug_of[cid] and cid != 627:
                payload["slug"] = SLUGS[cid]
            if cid in PARENTS and parent_of[cid] != resolve(PARENTS[cid]):
                payload["parent"] = resolve(PARENTS[cid])
            if payload:
                self.request("put", f"products/categories/{cid}", data=payload)
                print(f"updated {cid}: {payload}")

        # 5. product reassignments
        for pid in sorted(PRODUCT_MOVES):
            if desired[pid] == pcat[pid]:
                continue
            payload = {"categories": [{"id": cid} for cid in sorted(desired[pid])]}
            self.request("put", f"products/{pid}", data=payload)
            print(f"product {pid}: {sorted(pcat[pid])} -> {sorted(desired[pid])}")

        # 6. delete merge sources and redundant categories (leaves first)
        for cid in DELETE_ORDER:
            self.request("delete", f"products/categories/{cid}", params={"force": True})
            print(f"deleted {cid} ({name_of.get(cid, '?')})")

        # 7. verification
        cats_after = self.fetch_categories()
        prods_after = self.fetch_products()
        self.verify(cats_after, prods_after, new_ids)

        suffix = self.ts
        (CATEGORIES_DIR / f"site_1_categories_after_{suffix}.json").write_text(
            json.dumps(cats_after, ensure_ascii=False, indent=2), encoding="utf-8")
        (CATEGORIES_DIR / f"site_1_products_after_{suffix}.json").write_text(
            json.dumps(prods_after, ensure_ascii=False, indent=2), encoding="utf-8")
        (CATEGORIES_DIR / f"apply_log_{suffix}.json").write_text(
            json.dumps(self.log, ensure_ascii=False, indent=2), encoding="utf-8")

        print(f"\nverification passed: {len(cats_after)} categories, {len(prods_after)} products")
        print(f"artifacts saved with suffix {suffix}")

    # ------------------------------------------------------------------
    def verify(self, cats, prods, new_ids):
        ids = {c["id"] for c in cats}
        slugs = [unquote(c["slug"]) for c in cats]
        problems = []

        if len(cats) != 103:
            problems.append(f"category count {len(cats)} != 103")
        if len(prods) != 163:
            problems.append(f"product count {len(prods)} != 163")
        if len(set(slugs)) != len(slugs):
            problems.append("duplicate slugs remain")
        left = [i for i in REMOVED if i in ids]
        if left:
            problems.append(f"categories still present: {left}")

        for p in prods:
            cids = [cc["id"] for cc in p.get("categories", [])]
            if not cids:
                problems.append(f"product {p['id']} has no category")
            if any(cid not in ids for cid in cids):
                problems.append(f"product {p['id']} references missing category")

        by_id = {c["id"]: c for c in cats}
        for cid, want in RENAMES.items():
            if by_id[cid]["name"] != want:
                problems.append(f"name {cid}: {by_id[cid]['name']} != {want}")
        for cid, want in SLUGS.items():
            if unquote(by_id[cid]["slug"]) != want:
                problems.append(f"slug {cid}: {by_id[cid]['slug']} != {want}")
        for cid, want in PARENTS.items():
            tgt = new_ids[want] if isinstance(want, str) else want
            if by_id[cid]["parent"] != tgt:
                problems.append(f"parent {cid}: {by_id[cid]['parent']} != {tgt}")

        if problems:
            raise Abort("Verification failed:\n  - " + "\n  - ".join(problems))


def main():
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--dry-run", action="store_true", help="validate and print, no writes")
    group.add_argument("--apply", action="store_true", help="execute the plan")
    args = parser.parse_args()
    if not args.dry_run and not args.apply:
        parser.error("choose --dry-run or --apply")

    client = WooCommerceClient(1)
    if not client.test_connection():
        print("Cannot reach Site 1")
        return 1

    runner = Runner(client, apply=args.apply)
    try:
        result = runner.run()
    except Abort as e:
        print(f"\nABORTED: {e}")
        if runner.log:
            p = CATEGORIES_DIR / f"apply_log_aborted_{runner.ts}.json"
            p.write_text(json.dumps(runner.log, ensure_ascii=False, indent=2), encoding="utf-8")
            print(f"log: {p}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
