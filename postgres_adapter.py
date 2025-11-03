# Simple adapter example to swap sqlite<>postgres
import os
import psycopg2
from psycopg2.extras import RealDictCursor
from urllib.parse import urlparse

DATABASE_URL = os.environ.get('DATABASE_URL')

def get_conn():
    if not DATABASE_URL:
        raise RuntimeError('DATABASE_URL not set')
    return psycopg2.connect(DATABASE_URL)

def fetch_all(q, params=()):
    with get_conn() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(q, params)
            return cur.fetchall()

# usage example: fetch_all('SELECT * FROM records WHERE name ILIKE %s', ('%term%',))
