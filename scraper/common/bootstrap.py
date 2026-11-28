from scraper.common.migrate import run_migrations
from scraper.common.seed import seed_sites, seed_users

if __name__ == '__main__':
    run_migrations()
    seed_sites()
    seed_users()
