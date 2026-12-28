"""Simple SQLite-backed store for the WooCommerce sites used by the sync suite.

Credentials live in ``sites.db`` (gitignored). On first creation the database is
seeded from the legacy ``.env`` file so existing setups keep working; after that
the database is the single source of truth managed through ``sites_cli.py`` or
the interactive "Manage Sites" menu.
"""
from __future__ import annotations

import os
import re
import sqlite3
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional, Union
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent
DEFAULT_DB_PATH = ROOT / "sites.db"
DEFAULT_ENV_PATH = ROOT / ".env"

_ENV_KEY_RE = re.compile(r"^SITE_(\d+)_(DOMAIN|CONSUMER_KEY|CONSUMER_SECRET)$")


class SiteError(Exception):
    """Invalid site configuration or operation."""


class SiteNotFoundError(SiteError, ValueError):
    """Requested site does not exist in the database."""


@dataclass(frozen=True)
class Site:
    id: int
    name: str
    domain: str
    consumer_key: str
    consumer_secret: str

    @property
    def label(self) -> str:
        return f"{self.name} ({self.domain})"

    def masked_key(self) -> str:
        return _mask(self.consumer_key)

    def masked_secret(self) -> str:
        return _mask(self.consumer_secret)


def _mask(value: str) -> str:
    if not value:
        return ""
    if len(value) <= 8:
        return "*" * len(value)
    return f"{value[:6]}…{value[-4:]}"


def normalize_domain(domain: str) -> str:
    """Return a clean base URL (scheme + host, no trailing slash)."""
    value = (domain or "").strip()
    if not value:
        raise SiteError("Domain cannot be empty")
    if "://" not in value:
        value = f"https://{value}"
    parsed = urlparse(value)
    if not parsed.netloc:
        raise SiteError(f"Invalid domain: {domain}")
    return f"{parsed.scheme}://{parsed.netloc}".rstrip("/")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class SitesDB:
    """CRUD access to the sites database."""

    def __init__(self, path: Optional[Union[str, Path]] = None, auto_import: bool = True):
        env_path = os.environ.get("WOO_SYNC_DB")
        self.path = Path(path) if path else Path(env_path) if env_path else DEFAULT_DB_PATH
        is_new = not self.path.exists()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()
        if auto_import and is_new:
            self.import_from_env()

    # ------------------------------------------------------------------
    @contextmanager
    def _connect(self):
        conn = sqlite3.connect(self.path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS sites (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL UNIQUE COLLATE NOCASE,
                    domain TEXT NOT NULL UNIQUE COLLATE NOCASE,
                    consumer_key TEXT NOT NULL,
                    consumer_secret TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )

    @staticmethod
    def _to_site(row: sqlite3.Row) -> Site:
        return Site(
            id=int(row["id"]),
            name=row["name"],
            domain=row["domain"],
            consumer_key=row["consumer_key"],
            consumer_secret=row["consumer_secret"],
        )

    # ------------------------------------------------------------------
    def list(self) -> List[Site]:
        with self._connect() as conn:
            rows = conn.execute("SELECT * FROM sites ORDER BY id").fetchall()
        return [self._to_site(r) for r in rows]

    def count(self) -> int:
        with self._connect() as conn:
            return int(conn.execute("SELECT COUNT(*) FROM sites").fetchone()[0])

    def _find(self, identifier: Union[int, str]) -> Optional[sqlite3.Row]:
        with self._connect() as conn:
            if isinstance(identifier, int):
                return conn.execute("SELECT * FROM sites WHERE id = ?", (identifier,)).fetchone()
            text = str(identifier).strip()
            if not text:
                return None
            row = conn.execute("SELECT * FROM sites WHERE name = ?", (text,)).fetchone()
            if row:
                return row
            if text.isdigit():
                row = conn.execute("SELECT * FROM sites WHERE id = ?", (int(text),)).fetchone()
                if row:
                    return row
            candidates = [text]
            try:
                candidates.append(normalize_domain(text))
            except SiteError:
                pass
            for candidate in candidates:
                row = conn.execute(
                    "SELECT * FROM sites WHERE domain = ? COLLATE NOCASE", (candidate,)
                ).fetchone()
                if row:
                    return row
            return None

    def get(self, identifier: Union[int, str]) -> Optional[Site]:
        row = self._find(identifier)
        return self._to_site(row) if row else None

    def require(self, identifier: Union[int, str]) -> Site:
        site = self.get(identifier)
        if site is None:
            raise SiteNotFoundError(
                f"Site '{identifier}' not found. Add it with: python sites_cli.py add ..."
            )
        return site

    # ------------------------------------------------------------------
    def add(self, name: str, domain: str, consumer_key: str, consumer_secret: str) -> Site:
        name = (name or "").strip()
        if not name:
            raise SiteError("Site name cannot be empty")
        domain = normalize_domain(domain)
        consumer_key = (consumer_key or "").strip()
        consumer_secret = (consumer_secret or "").strip()
        if not consumer_key or not consumer_secret:
            raise SiteError("Consumer key and secret are required")
        now = _now()
        try:
            with self._connect() as conn:
                cur = conn.execute(
                    "INSERT INTO sites (name, domain, consumer_key, consumer_secret, created_at, updated_at) "
                    "VALUES (?, ?, ?, ?, ?, ?)",
                    (name, domain, consumer_key, consumer_secret, now, now),
                )
                site_id = int(cur.lastrowid)
        except sqlite3.IntegrityError:
            existing = self.get(name) or self.get(domain)
            if existing:
                raise SiteError(
                    f"A site with this name or domain already exists: {existing.label}"
                )
            raise SiteError("A site with this name or domain already exists")
        return Site(site_id, name, domain, consumer_key, consumer_secret)

    def update(
        self,
        identifier: Union[int, str],
        name: Optional[str] = None,
        domain: Optional[str] = None,
        consumer_key: Optional[str] = None,
        consumer_secret: Optional[str] = None,
    ) -> Site:
        site = self.require(identifier)
        fields = {}
        if name is not None:
            name = name.strip()
            if not name:
                raise SiteError("Site name cannot be empty")
            fields["name"] = name
        if domain is not None:
            fields["domain"] = normalize_domain(domain)
        if consumer_key is not None:
            fields["consumer_key"] = consumer_key.strip()
        if consumer_secret is not None:
            fields["consumer_secret"] = consumer_secret.strip()
        if not fields:
            return site
        fields["updated_at"] = _now()
        assignments = ", ".join(f"{k} = ?" for k in fields)
        try:
            with self._connect() as conn:
                conn.execute(
                    f"UPDATE sites SET {assignments} WHERE id = ?",
                    (*fields.values(), site.id),
                )
        except sqlite3.IntegrityError:
            raise SiteError("Another site already uses that name or domain")
        return self.require(site.id)

    def remove(self, identifier: Union[int, str]) -> Site:
        site = self.require(identifier)
        with self._connect() as conn:
            conn.execute("DELETE FROM sites WHERE id = ?", (site.id,))
        return site

    # ------------------------------------------------------------------
    def import_from_env(self, env_path: Optional[Union[str, Path]] = None) -> List[Site]:
        """Seed the database from a legacy .env file. Returns newly added sites."""
        from dotenv import dotenv_values

        path = Path(env_path) if env_path else DEFAULT_ENV_PATH
        if not path.exists():
            return []

        values = dotenv_values(path)
        grouped: dict[str, dict[str, str]] = {}
        for key, value in values.items():
            match = _ENV_KEY_RE.match(key or "")
            if not match or not value:
                continue
            number, field = match.groups()
            grouped.setdefault(number, {})[field] = str(value).strip()

        added: List[Site] = []
        for number in sorted(grouped, key=lambda n: int(n)):
            entry = grouped[number]
            domain = entry.get("DOMAIN")
            consumer_key = entry.get("CONSUMER_KEY")
            consumer_secret = entry.get("CONSUMER_SECRET")
            if not (domain and consumer_key and consumer_secret):
                continue
            normalized = normalize_domain(domain)
            if self.get(normalized):
                continue
            host = urlparse(normalized).hostname or f"site_{number}"
            base_name = re.sub(r"^www\.", "", host).split(".")[0]
            name = re.sub(r"[^A-Za-z0-9_-]+", "_", base_name) or f"site_{number}"
            candidate = name
            suffix = 2
            while self.get(candidate):
                candidate = f"{name}_{suffix}"
                suffix += 1
            added.append(self.add(candidate, normalized, consumer_key, consumer_secret))
        return added


def default_db() -> SitesDB:
    return SitesDB()


def resolve_site(identifier: Union[Site, int, str], db: Optional[SitesDB] = None) -> Site:
    """Resolve a Site, site ID, site name or domain to a Site."""
    if isinstance(identifier, Site):
        return identifier
    site = (db or default_db()).get(identifier)
    if site is None:
        raise SiteNotFoundError(
            f"Site '{identifier}' not found. Add it with: python sites_cli.py add ..."
        )
    return site
