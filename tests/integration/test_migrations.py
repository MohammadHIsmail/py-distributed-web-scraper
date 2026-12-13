from scraper.common.db import pool
from scraper.common.migrate import run_migrations

# Every table the schema must create; extend this set when a migration adds a table.
EXPECTED = {
    'sites',
    'users',
    'crawls',
    'crawl_urls',
    'pages',
    'fetches',
    'documents',
    'document_versions',
    'content_blocks',
    'links',
    'attachments',
    'dead_letter_jobs',
    'validation_rejections',
    'embedding_cache',
    'model_usage',
    'model_dead_letters',
    'chunks',
    'qa_requests',
    'kg_node',
    'kg_alias',
    'kg_edge',
    'kg_evidence',
    'kg_merge_log',
    'kg_rejected',
    'extraction_cache',
    'kg_community',
    'kg_community_member',
}


# Running the migrations twice proves they are safe to repeat, as the schema_migrations table promises.
def test_migrations_can_run_twice_and_create_every_table():
    run_migrations()
    run_migrations()
    with pool().connection() as conn:
        rows = conn.execute(
            "SELECT tablename FROM pg_tables WHERE schemaname = 'public'"
        ).fetchall()
    assert EXPECTED <= {row['tablename'] for row in rows}
