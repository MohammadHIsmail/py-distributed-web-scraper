import os

import httpx
from dotenv import load_dotenv

load_dotenv()
API = os.getenv('API_URL', 'http://localhost:8080/api')


def login(email: str, password: str) -> httpx.Client:
    client = httpx.Client(base_url=API, timeout=30)
    response = client.post('/auth/token', json={'email': email, 'password': password})
    response.raise_for_status()
    client.headers['Authorization'] = 'Bearer ' + response.json()['access_token']
    return client


def admin_client() -> httpx.Client:
    return login(os.environ['ADMIN_EMAIL'], os.environ['ADMIN_PASSWORD'])
