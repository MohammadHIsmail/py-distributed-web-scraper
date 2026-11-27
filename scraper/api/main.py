from fastapi import FastAPI

app = FastAPI(title='Distributed Web Scraper API', version='0.1.0', root_path='/api')


@app.get('/health', tags=['health'])
def health() -> dict:
    return {'status': 'ok'}
