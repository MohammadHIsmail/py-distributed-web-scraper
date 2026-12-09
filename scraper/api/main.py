from fastapi import FastAPI

from scraper.api.routers import auth, crawls, documents, graph, health, rag, search

# root_path='/api' matches the UI's /api prefix, so the Swagger page finds the API behind the proxy.
app = FastAPI(
    title='Distributed Web Scraper API',
    version='1.0.1',
    root_path='/api',
    description='Crawl control, cleaned documents, full-text search and dead-letter management. '
    'Log in with POST /auth/login (cookie) or POST /auth/token (bearer).',
)
# Each router file defines its own routes; they are all mounted here.
for module in (health, auth, crawls, documents, search, rag, graph):
    app.include_router(module.router)
