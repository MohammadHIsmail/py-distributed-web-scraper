import yaml
from argon2 import PasswordHasher
from psycopg.types.json import Jsonb

from scraper.common.config import get_settings
from scraper.common.db import pool


# Loads config/sites.yml into the sites table. Safe to re-run: editing the YAML and seeding again
# updates the existing rows.
def seed_sites() -> None:
    with open(get_settings().sites_file) as handle:
        data = yaml.safe_load(handle)
    with pool().connection() as conn:
        for site in data['sites']:
            # The fixed fields become columns; everything else (seeds, selectors, limits) goes into the JSONB config.
            config = {
                k: v
                for k, v in site.items()
                if k not in ('key', 'name', 'base_url', 'fetch_mode', 'rps')
            }
            conn.execute(
                'INSERT INTO sites (key, name, base_url, fetch_mode, rps, config) '
                'VALUES (%s, %s, %s, %s, %s, %s) '
                'ON CONFLICT (key) DO UPDATE SET name = EXCLUDED.name, '
                'base_url = EXCLUDED.base_url, fetch_mode = EXCLUDED.fetch_mode, '
                'rps = EXCLUDED.rps, config = EXCLUDED.config',
                (
                    site['key'],
                    site['name'],
                    site['base_url'],
                    site['fetch_mode'],
                    site['rps'],
                    Jsonb(config),
                ),
            )


# Creates the admin and viewer accounts from .env. DO NOTHING keeps existing users, so changing a
# password in .env later does not overwrite the stored hash.
def seed_users() -> None:
    s = get_settings()
    hasher = PasswordHasher()
    with pool().connection() as conn:
        for email, password, role in (
            (s.admin_email, s.admin_password, 'admin'),
            (s.viewer_email, s.viewer_password, 'viewer'),
        ):
            conn.execute(
                'INSERT INTO users (email, password_hash, role) VALUES (%s, %s, %s) '
                'ON CONFLICT (email) DO NOTHING',
                (email, hasher.hash(password), role),
            )
