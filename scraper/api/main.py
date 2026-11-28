from fastapi import FastAPI

from scraper.api.routers import auth, crawls, health

# root_path='/api' matches the UI's /api prefix, so the Swagger page finds the API behind the proxy.
app = FastAPI(title='Distributed Web Scraper API', version='0.1.0', root_path='/api')

# Each router file defines its own routes; they are all mounted here.
for module in (health, auth, crawls):
    app.include_router(module.router)
