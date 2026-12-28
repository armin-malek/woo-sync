"""Mirror the source site's product-category taxonomy onto a destination site.

The plain sync is additive: it matches categories by name/slug and only creates
missing ones, so renames, slug changes, reparenting and deletions never reach the
destination. This module keeps a persistent source->destination category ID map
and applies the full taxonomy:

  * create categories that do not exist on the destination,
  * rename / re-slug / reparent existing ones,
  * move products out of legacy (merged) categories and delete emptied legacy
    categories that no longer exist on the source.

Nothing is ever done to destination-only categories, and a category is only
deleted when it has no products left.
"""
import csv
import json
import sys
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import unquote
from typing import Dict, List, Optional, Tuple

from rich.console import Console
from rich.table import Table

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from woocommerce_client import WooCommerceClient, client_for  # noqa: E402
from sync_paths import load_pair_map, redirect_map_path, save_pair_map  # noqa: E402

console = Console()

CATEGORIES_DIR = ROOT / "categories"
CONFIG_PATH = CATEGORIES_DIR / "mirror_config.json"
TMP_SLUG = "__sync_tmp__"


class MirrorError(Exception):
    pass


def category_slug(cat: Dict) -> str:
    return unquote(cat.get("slug", ""))


class TaxonomyMirror:
    """Mirror a source taxonomy onto a destination site."""

    def __init__(self, source=None, destination=None):
        # Defaults (IDs 1 and 2) preserve the original two-site behaviour.
        self.source = client_for(source if source is not None else 1)
        self.dest = client_for(destination if destination is not None else 2)
        # The destination host may be slower; give reads/writes more headroom.
        self.source.api.timeout = 60
        self.dest.api.timeout = 60
        self.legacy = self._load_legacy()
        self.config = self._load_config()

    # ------------------------------------------------------------------
    # Data loading
    # ------------------------------------------------------------------
    @staticmethod
    def _fetch(client: WooCommerceClient, endpoint: str, extra: Optional[Dict] = None) -> List[Dict]:
        items, page = [], 1
        while True:
            params = {"per_page": 100, "page": page, "orderby": "id", "order": "asc",
                      "_cb": uuid.uuid4().hex}
            if extra:
                params.update(extra)
            response = None
            for attempt in range(3):
                try:
                    response = client.api.get(endpoint, params=params)
                    break
                except Exception as exc:
                    if attempt == 2:
                        raise MirrorError(f"GET {endpoint} failed after retries: {exc}")
                    time.sleep(2 * (attempt + 1))
            if response.status_code != 200:
                raise MirrorError(f"GET {endpoint} failed: {response.status_code} {response.text[:200]}")
            batch = response.json()
            if not batch:
                break
            items.extend(batch)
            if len(batch) < 100:
                break
            page += 1
        return items

    def _load_legacy(self) -> Dict[int, Dict]:
        """Load the pre-change source export (used to find each category's old identity)."""
        candidates = []
        for path in CATEGORIES_DIR.glob("backup_categories_*.json"):
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
                candidates.append((len(data), path, data))
            except Exception:
                continue
        if not candidates:
            return {}
        _, path, data = max(candidates, key=lambda x: x[0])
        console.print(f"[dim]Legacy source taxonomy: {path.name} ({len(data)} categories)[/dim]")
        return {
            int(c["id"]): {
                "name": c["name"],
                "slug": unquote(c["slug"]),
                "parent": int(c.get("parent") or 0),
            }
            for c in data
        }

    def _load_config(self) -> Dict:
        if CONFIG_PATH.exists():
            try:
                data = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
                data["merge_targets"] = {int(k): int(v) for k, v in data.get("merge_targets", {}).items()}
                return data
            except Exception as exc:
                raise MirrorError(f"Invalid {CONFIG_PATH.name}: {exc}")
        return {"merge_targets": {}}

    def _load_saved_map(self) -> Optional[Dict]:
        data = load_pair_map(self.source.site, self.dest.site)
        if not data:
            return None
        if data.get("source") != self.source.domain or data.get("dest") != self.dest.domain:
            return None
        return data

    # ------------------------------------------------------------------
    # Mapping
    # ------------------------------------------------------------------
    def _bootstrap(self, src: List[Dict], dst: List[Dict],
                   saved: Optional[Dict]) -> Tuple[Dict[int, int], Dict[int, int], List[int], Dict[int, int]]:
        dst_ids = {c["id"] for c in dst}
        by_slug: Dict[str, Dict] = {}
        by_name: Dict[str, Dict] = {}
        for c in dst:
            by_slug.setdefault(category_slug(c), c)
            by_name.setdefault(c["name"].strip().lower(), c)

        saved_map = {}
        if saved:
            saved_map = {int(k): int(v) for k, v in saved.get("map", {}).items()}

        claimed: Dict[int, int] = {}
        mapping: Dict[int, int] = {}

        # 1. previous persisted map wins
        for sc in src:
            did = saved_map.get(sc["id"])
            if did in dst_ids and did not in claimed:
                mapping[sc["id"]] = did
                claimed[did] = sc["id"]

        # 2. legacy identity (destination was built from the old source taxonomy)
        for sc in src:
            if sc["id"] in mapping:
                continue
            leg = self.legacy.get(sc["id"])
            if not leg:
                continue
            cand = by_slug.get(leg["slug"]) or by_name.get(leg["name"].strip().lower())
            if cand and cand["id"] not in claimed:
                mapping[sc["id"]] = cand["id"]
                claimed[cand["id"]] = sc["id"]

        # 3. current name/slug
        for sc in src:
            if sc["id"] in mapping:
                continue
            cand = by_slug.get(category_slug(sc)) or by_name.get(sc["name"].strip().lower())
            if cand and cand["id"] not in claimed:
                mapping[sc["id"]] = cand["id"]
                claimed[cand["id"]] = sc["id"]

        # 4. tombstones = categories that existed before but are gone from the source
        src_ids = {sc["id"] for sc in src}
        tombstones: Dict[int, int] = {}
        for lid, leg in sorted(self.legacy.items()):
            if lid in src_ids:
                continue
            cand = by_slug.get(leg["slug"]) or by_name.get(leg["name"].strip().lower())
            if cand and cand["id"] not in claimed:
                tombstones[lid] = cand["id"]
                claimed[cand["id"]] = lid

        unresolved = [sc["id"] for sc in src if sc["id"] not in mapping]

        # 5. duplicates: destination copies of a source category created by an
        # earlier additive sync (same name or slug, but not the chosen twin)
        source_slugs: Dict[str, int] = {}
        source_names: Dict[str, int] = {}
        for sc in src:
            source_slugs.setdefault(category_slug(sc), sc["id"])
            source_names.setdefault(sc["name"].strip().lower(), sc["id"])

        duplicates: Dict[int, int] = {}
        for c in dst:
            if c["id"] in claimed:
                continue
            target = source_slugs.get(category_slug(c)) or source_names.get(
                c["name"].strip().lower())
            if target is not None and mapping.get(target) != c["id"]:
                duplicates[c["id"]] = target

        return mapping, tombstones, unresolved, duplicates

    @staticmethod
    def _depth(cats: Dict[int, Dict], cid: int) -> int:
        depth, cur, seen = 1, cats.get(cid, {}).get("parent", 0), set()
        while cur and cur in cats and cur not in seen:
            seen.add(cur)
            depth += 1
            cur = cats[cur]["parent"]
        return depth

    @staticmethod
    def _path(slugs: Dict[int, str], parents: Dict[int, int], cid: int) -> str:
        parts, cur, seen = [], cid, set()
        while cur and cur in slugs and cur not in seen:
            seen.add(cur)
            parts.append(slugs[cur])
            cur = parents.get(cur, 0)
        return "/product-category/" + "/".join(reversed(parts)) + "/"

    # ------------------------------------------------------------------
    # Planning / preview
    # ------------------------------------------------------------------
    def _plan(self):
        src = self._fetch(self.source, "products/categories")
        dst = self._fetch(self.dest, "products/categories")
        saved = self._load_saved_map()
        mapping, tombstones, unresolved, duplicates = self._bootstrap(src, dst, saved)

        if len(set(mapping.values())) != len(mapping):
            raise MirrorError("Two source categories map to the same destination category.")
        overlap = set(mapping.values()) & set(tombstones.values())
        if overlap:
            raise MirrorError(f"Tombstones overlap mapped categories: {sorted(overlap)}")
        if set(duplicates) & set(mapping.values()):
            raise MirrorError("A duplicate is also a mapped category.")

        src_by_id = {c["id"]: c for c in src}
        dst_by_id = {c["id"]: c for c in dst}

        changes = []
        unresolved_set = set(unresolved)
        for sc in src:
            did = mapping.get(sc["id"])
            if not did:
                continue
            dc = dst_by_id[did]
            parent_src = sc.get("parent") or 0
            if parent_src in mapping:
                target_parent = mapping[parent_src]
            elif parent_src in unresolved_set:
                target_parent = -1  # will be created in this run
            else:
                target_parent = 0
            item = {
                "source_id": sc["id"],
                "dest_id": did,
                "name": (dc["name"], sc["name"]),
                "slug": (category_slug(dc), category_slug(sc)),
                "parent": (dc["parent"], target_parent),
            }
            if item["name"][0] != item["name"][1] or item["slug"][0] != item["slug"][1] \
                    or item["parent"][0] != item["parent"][1]:
                changes.append(item)

        creates = [src_by_id[i] for i in unresolved]

        return {
            "src": src, "dst": dst, "src_by_id": src_by_id, "dst_by_id": dst_by_id,
            "mapping": mapping, "tombstones": tombstones, "unresolved": unresolved,
            "changes": changes, "creates": creates, "saved": saved,
            "config": self.config, "duplicates": duplicates,
        }

    def _print_plan(self, plan: Dict) -> None:
        dest_name = self.dest.site_name
        mapping = plan["mapping"]
        changes = plan["changes"]
        creates = plan["creates"]
        tombstones = plan["tombstones"]

        console.print(f"Source categories: {len(plan['src'])} | "
                      f"Destination categories: {len(plan['dst'])}")
        console.print(f"Mapped: {len(mapping)} | To change: {len(changes)} | "
                      f"To create: {len(creates)} | Legacy to remove: {len(tombstones)}")

        if creates:
            table = Table(title=f"Categories to create on {dest_name}")
            table.add_column("Source ID", style="cyan")
            table.add_column("Name", style="green")
            for c in creates:
                table.add_row(str(c["id"]), c["name"])
            console.print(table)

        shown = 0
        if changes:
            table = Table(title=f"Categories to update on {dest_name} ({len(changes)})")
            table.add_column("Src ID", style="cyan")
            table.add_column("Dest ID", style="cyan")
            table.add_column("Name change")
            table.add_column("Slug change")
            table.add_column("Parent change")
            for item in changes:
                name = "" if item["name"][0] == item["name"][1] else f'{item["name"][0]} → {item["name"][1]}'
                slug = "" if item["slug"][0] == item["slug"][1] else f'{item["slug"][0]} → {item["slug"][1]}'
                if item["parent"][0] == item["parent"][1]:
                    parent = ""
                elif item["parent"][1] == -1:
                    parent = f'{item["parent"][0]} → new'
                else:
                    parent = f'{item["parent"][0]} → {item["parent"][1]}'
                table.add_row(str(item["source_id"]), str(item["dest_id"]), name, slug, parent)
                shown += 1
                if shown >= 60:
                    break
            console.print(table)

        if tombstones:
            table = Table(title=f"Legacy destination categories ({len(tombstones)})")
            table.add_column("Legacy src ID", style="cyan")
            table.add_column("Dest ID", style="cyan")
            table.add_column("Merge target", style="green")
            for lid, did in sorted(tombstones.items()):
                target = plan.get("config", {}).get("merge_targets", {}).get(lid)
                table.add_row(str(lid), str(did), str(target or "delete only"))
            console.print(table)

        duplicates = plan.get("duplicates", {})
        if duplicates:
            table = Table(title=f"Duplicate destination categories to remove ({len(duplicates)})")
            table.add_column("Dest ID", style="cyan")
            table.add_column("Name")
            table.add_column("Mapped source", style="green")
            for did, sid in sorted(duplicates.items()):
                dc = plan["dst_by_id"].get(did, {})
                sc = plan["src_by_id"].get(sid, {})
                table.add_row(str(did), dc.get("name", "?"), f'{sid} {sc.get("name", "")}')
            console.print(table)

    # ------------------------------------------------------------------
    # Apply
    # ------------------------------------------------------------------
    def apply_structure(self) -> None:
        plan = self._plan()
        self._print_plan(plan)

        src = plan["src"]
        src_by_id = plan["src_by_id"]
        dst_by_id = dict(plan["dst_by_id"])
        mapping = dict(plan["mapping"])
        tombstones = dict(plan["tombstones"])
        duplicates = dict(plan["duplicates"])
        dst_ids = {c["id"] for c in plan["dst"]}

        # Persist the mapping before mutating anything, so an interrupted run
        # can resume using the same source->destination identities.
        self._save_map(mapping, tombstones, duplicates)

        # snapshot old destination URLs before touching anything
        old_slugs = {c["id"]: category_slug(c) for c in plan["dst"]}
        old_parents = {c["id"]: c["parent"] for c in plan["dst"]}
        old_paths = {c["id"]: self._path(old_slugs, old_parents, c["id"]) for c in plan["dst"]}

        target_slugs = {category_slug(sc) for sc in src}
        mapped_ids = set(mapping.values())

        # destination-only category holding a slug we need -> refuse to touch it
        conflicts = [
            c for c in plan["dst"]
            if c["id"] not in mapped_ids and c["id"] not in tombstones.values()
            and c["id"] not in duplicates
            and category_slug(c) in target_slugs
        ]
        if conflicts:
            raise MirrorError(
                "Destination-only categories hold slugs needed by the source: "
                + ", ".join(f'{c["id"]} ({c["name"]})' for c in conflicts)
                + ". Nothing was changed."
            )

        # Phase A: free every slug that is going to change or be reused.
        for item in plan["changes"]:
            did = item["dest_id"]
            if item["slug"][0] != item["slug"][1]:
                temp = f"{TMP_SLUG}{did}"
                if temp in {category_slug(c) for c in plan["dst"]}:
                    raise MirrorError(f"Temporary slug collision: {temp}")
                self._put_category(did, {"slug": temp})
        for lid, did in tombstones.items():
            if did in dst_by_id and category_slug(dst_by_id[did]) in target_slugs:
                temp = f"{TMP_SLUG}{did}"
                self._put_category(did, {"slug": temp})
        for did in duplicates:
            if did in dst_by_id:
                self._put_category(did, {"slug": f"{TMP_SLUG}{did}"})

        # Phase B: create missing categories, parents first.
        pending = [sc for sc in src if sc["id"] not in mapping]
        pending.sort(key=lambda c: self._depth(src_by_id, c["id"]))
        for sc in pending:
            parent_src = sc.get("parent") or 0
            parent_dest = mapping.get(parent_src, 0) if parent_src else 0
            payload = {"name": sc["name"], "slug": category_slug(sc), "parent": parent_dest}
            created = self._post_category(payload)
            if category_slug(created) != category_slug(sc):
                raise MirrorError(
                    f"WordPress changed the slug of {sc['name']}: "
                    f"{category_slug(created)} != {category_slug(sc)}"
                )
            mapping[sc["id"]] = created["id"]
            dst_by_id[created["id"]] = created
            console.print(f"[green]Created[/green] {sc['name']} (dest id {created['id']})")

        # Phase C: final name / slug / parent for every mapped category.
        for sc in src:
            did = mapping[sc["id"]]
            dc = dst_by_id.get(did)
            if not dc:
                raise MirrorError(f"Mapped destination category {did} disappeared")
            payload = {}
            if dc["name"] != sc["name"]:
                payload["name"] = sc["name"]
            if category_slug(dc) != category_slug(sc):
                payload["slug"] = category_slug(sc)
            parent_dest = mapping.get(sc.get("parent") or 0, 0) if sc.get("parent") else 0
            if dc["parent"] != parent_dest:
                payload["parent"] = parent_dest
            if payload:
                updated = self._put_category(did, payload)
                dst_by_id[did] = updated

        self._write_redirects(plan, mapping, tombstones, duplicates, old_paths)
        self._save_map(mapping, tombstones, duplicates)
        self._verify(src, src_by_id, mapping)

        console.print("[bold green]✓ Taxonomy structure mirrored[/bold green]")
        pending_cleanup = len(tombstones) + len(plan["duplicates"])
        if pending_cleanup:
            console.print(
                f"[yellow]Run the cleanup to remove {pending_cleanup} old/duplicate categories "
                f"(after products are re-synced).[/yellow]"
            )

    def cleanup_legacy(self, dry_run: bool = False) -> None:
        saved = self._load_saved_map()
        if not saved:
            raise MirrorError("No category map yet - run the mirror structure step first.")
        mapping = {int(k): int(v) for k, v in saved.get("map", {}).items()}
        tombstones = {int(k): int(v) for k, v in saved.get("tombstones", {}).items()}
        duplicates = {int(k): int(v) for k, v in saved.get("duplicates", {}).items()}
        if not tombstones and not duplicates:
            console.print("[green]No legacy or duplicate categories left to remove.[/green]")
            return

        dst = self._fetch(self.dest, "products/categories")
        dst_by_id = {c["id"]: c for c in dst}
        alive = {c["id"] for c in dst}

        items = []
        for lid, did in tombstones.items():
            items.append(("legacy", lid, did, self.config.get("merge_targets", {}).get(lid)))
        for did, sid in duplicates.items():
            items.append(("duplicate", did, did, sid))
        items.sort(key=lambda x: self._depth(dst_by_id, x[2]), reverse=True)

        console.print(f"Categories to remove: {len(items)}"
                      + (" [dim](preview)[/dim]" if dry_run else ""))

        removed_legacy, removed_duplicates, skipped, planned = [], [], [], []
        for kind, key, did, target_src in items:
            if did not in dst_by_id or did not in alive:
                if kind == "legacy":
                    removed_legacy.append(key)
                else:
                    removed_duplicates.append(key)
                continue

            dc = dst_by_id[did]
            label = f'{dc["name"]} (#{did})'
            if kind == "duplicate":
                label = f'{dc["name"]} (#{did}, duplicate of source {target_src})'

            children = [c for c in dst if c["parent"] == did and c["id"] in alive]
            if children:
                skipped.append((label, f"has {len(children)} child categories"))
                continue

            target_dest = mapping.get(target_src) if target_src else None
            products = self._fetch(self.dest, "products", {"category": did, "status": "any"})
            if products:
                if not target_dest or target_dest == did:
                    skipped.append((label, f"{len(products)} products, no safe target"))
                    continue
                if dry_run:
                    planned.append((label,
                                    f"move {len(products)} products -> {target_dest}, then delete"))
                    alive.discard(did)
                    continue
                for product in products:
                    ids = [c["id"] for c in product.get("categories", [])]
                    new_ids = (set(ids) - {did}) | {target_dest}
                    if not new_ids:
                        raise MirrorError(f"Product {product['id']} would lose all categories")
                    response = self.dest.api.put(
                        f"products/{product['id']}",
                        data={"categories": [{"id": cid} for cid in sorted(new_ids)]},
                    )
                    if response.status_code not in (200, 201):
                        raise MirrorError(
                            f"Failed to move product {product['id']}: {response.status_code}"
                        )
                console.print(f"[green]Moved {len(products)} products[/green] "
                              f"from {dc['name']} to destination id {target_dest}")
                products = self._fetch(self.dest, "products", {"category": did, "status": "any"})
                if products:
                    skipped.append((label, f"{len(products)} products remain after move"))
                    continue

            if dry_run:
                planned.append((label, "delete"))
                alive.discard(did)
                continue

            response = self.dest.api.delete(f"products/categories/{did}", params={"force": True})
            if response.status_code != 200:
                raise MirrorError(f"Failed to delete category {did}: {response.status_code}")
            alive.discard(did)
            dst_by_id.pop(did, None)
            if kind == "legacy":
                removed_legacy.append(key)
            else:
                removed_duplicates.append(key)
            console.print(f"[green]Deleted[/green] {label}")

        if dry_run:
            if planned:
                table = Table(title=f"Planned cleanup ({len(planned)})")
                table.add_column("Category")
                table.add_column("Action", style="green")
                for label, action in planned:
                    table.add_row(label, action)
                console.print(table)
            if skipped:
                self._print_skipped(skipped)
            console.print("[cyan]Preview only - nothing was deleted.[/cyan]")
            return

        for lid in removed_legacy:
            tombstones.pop(lid, None)
        for did in removed_duplicates:
            duplicates.pop(did, None)
        self._save_map(mapping, tombstones, duplicates)

        if skipped:
            self._print_skipped(skipped)
            console.print("[yellow]Re-run cleanup after the product sync to finish these.[/yellow]")
        else:
            console.print("[bold green]✓ Legacy cleanup complete[/bold green]")

    @staticmethod
    def _print_skipped(skipped) -> None:
        table = Table(title="Skipped categories")
        table.add_column("Category")
        table.add_column("Reason", style="yellow")
        for label, reason in skipped:
            table.add_row(label, reason)
        console.print(table)

    # ------------------------------------------------------------------
    # API helpers
    # ------------------------------------------------------------------
    def _put_category(self, cid: int, payload: Dict) -> Dict:
        response = self.dest.api.put(f"products/categories/{cid}", data=payload)
        if response.status_code != 200:
            raise MirrorError(f"PUT category {cid} failed: {response.status_code} {response.text[:200]}")
        return response.json()

    def _post_category(self, payload: Dict) -> Dict:
        response = self.dest.api.post("products/categories", data=payload)
        if response.status_code not in (200, 201):
            raise MirrorError(
                f"POST category {payload.get('name')} failed: {response.status_code} {response.text[:200]}"
            )
        return response.json()

    # ------------------------------------------------------------------
    # Output
    # ------------------------------------------------------------------
    def _write_redirects(self, plan: Dict, mapping: Dict[int, int],
                         tombstones: Dict[int, int], duplicates: Dict[int, int],
                         old_paths: Dict[int, str]) -> None:
        new_slugs = {cid: category_slug(sc) for cid, sc in
                     ((mapping[sc["id"]], sc) for sc in plan["src"])}
        new_parents = {mapping[sc["id"]]: mapping.get(sc.get("parent") or 0, 0)
                       for sc in plan["src"]}
        rows = []
        for sc in plan["src"]:
            did = mapping[sc["id"]]
            old = old_paths.get(did, "")
            new = self._path(new_slugs, new_parents, did)
            if old and new and old != new:
                rows.append([did, old, new, "301", "category"])

        for lid, did in sorted(tombstones.items()):
            old = old_paths.get(did)
            if not old:
                continue
            target_src = self.config.get("merge_targets", {}).get(lid)
            target_dest = mapping.get(target_src) if target_src else None
            new = self._path(new_slugs, new_parents, target_dest) if target_dest else "/"
            rows.append([did, old, new, "301", f"legacy {lid}"])

        for did, sid in sorted(duplicates.items()):
            old = old_paths.get(did)
            target_dest = mapping.get(sid)
            if not old or not target_dest:
                continue
            new = self._path(new_slugs, new_parents, target_dest)
            rows.append([did, old, new, "301", f"duplicate of source {sid}"])

        REDIRECT_PATH = redirect_map_path(self.source.site, self.dest.site)
        REDIRECT_PATH.parent.mkdir(parents=True, exist_ok=True)
        with open(REDIRECT_PATH, "w", encoding="utf-8-sig", newline="") as fh:
            writer = csv.writer(fh)
            writer.writerow(["category_id", "old_url", "new_url", "status", "note"])
            writer.writerows(rows)
        console.print(f"[dim]Redirect map: {REDIRECT_PATH} ({len(rows)} rows)[/dim]")

    def _save_map(self, mapping: Dict[int, int], tombstones: Dict[int, int],
                  duplicates: Optional[Dict[int, int]] = None) -> None:
        payload = {
            "source": self.source.domain,
            "dest": self.dest.domain,
            "updated_at": datetime.now(timezone.utc).isoformat(),
            "map": {str(k): v for k, v in sorted(mapping.items())},
            "tombstones": {str(k): v for k, v in sorted(tombstones.items())},
            "duplicates": {str(k): v for k, v in sorted((duplicates or {}).items())},
        }
        save_pair_map(self.source.site, self.dest.site, payload)

    def _verify(self, src: List[Dict], src_by_id: Dict[int, Dict], mapping: Dict[int, int]) -> None:
        dst = self._fetch(self.dest, "products/categories")
        dst_by_id = {c["id"]: c for c in dst}
        problems = []
        for sc in src:
            did = mapping.get(sc["id"])
            if did not in dst_by_id:
                problems.append(f"{sc['name']}: missing on destination")
                continue
            dc = dst_by_id[did]
            if dc["name"] != sc["name"]:
                problems.append(f"{sc['name']}: name is {dc['name']}")
            if category_slug(dc) != category_slug(sc):
                problems.append(f"{sc['name']}: slug is {category_slug(dc)}")
            expected_parent = mapping.get(sc.get("parent") or 0, 0) if sc.get("parent") else 0
            if dc["parent"] != expected_parent:
                problems.append(f"{sc['name']}: parent {dc['parent']} != {expected_parent}")
        if problems:
            raise MirrorError("Verification failed:\n  - " + "\n  - ".join(problems[:20]))

    # ------------------------------------------------------------------
    # Public entry points
    # ------------------------------------------------------------------
    def preview(self) -> None:
        plan = self._plan()
        self._print_plan(plan)
        merged = self.config.get("merge_targets", {})
        if merged:
            console.print("\n[dim]Merge targets configured for legacy categories: "
                          + ", ".join(f"{k}→{v}" for k, v in sorted(merged.items())) + "[/dim]")
        console.print("\n[cyan]Preview only - nothing was written.[/cyan]")

    def prepare_map(self) -> Dict:
        """Persist the source->destination map for previews (no site changes)."""
        plan = self._plan()
        self._save_map(plan["mapping"], plan["tombstones"], plan["duplicates"])
        self._print_plan(plan)
        return plan
