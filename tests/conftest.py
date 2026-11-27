import os

import pytest

# Values are set only when missing, so an environment variable can override them.
TEST_DATABASE = os.environ.get(
    'TEST_DATABASE_URL', 'postgresql://scraper:change-me@localhost:5432/scraper_test'
)
DEFAULTS = {
    'DATABASE_URL': TEST_DATABASE,
    'REDIS_URL': 'redis://localhost:6379/1',
    'AMQP_URL': 'amqp://scraper:change-me@localhost:5672//',
    'USER_AGENT': 'TestBot/1.0 (+mailto:test@example.com)',
    'CONTACT_EMAIL': 'test@example.com',
    'JWT_SECRET': 'test-secret-test-secret-test-secret-123',
    'ADMIN_EMAIL': 'admin@example.com',
    'ADMIN_PASSWORD': 'admin-pass',
    'VIEWER_EMAIL': 'viewer@example.com',
    'VIEWER_PASSWORD': 'viewer-pass',
}
for key, value in DEFAULTS.items():
    os.environ.setdefault(key, value)


def pytest_collection_modifyitems(items):
    for item in items:
        if '/integration/' in item.nodeid.replace('\\', '/'):
            item.add_marker(pytest.mark.integration)
