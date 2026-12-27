import json, logging, os, psycopg2, redis
from psycopg2.extras import RealDictCursor
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(message)s")
logger = logging.getLogger(__name__)

app = FastAPI(
    title="Каталог товаров (Практическая работа)",
    description="Учебное приложение на Docker Compose: FastAPI + PostgreSQL + Redis"
)

DB_HOST = os.getenv("DB_HOST", "db")
DB_NAME = os.getenv("POSTGRES_DB", "shop")
DB_USER = os.getenv("POSTGRES_USER", "admin")
DB_PASS = os.getenv("POSTGRES_PASSWORD", "secret")
REDIS_HOST = os.getenv("REDIS_HOST", "redis")

redis_client = redis.Redis(host=REDIS_HOST, port=6379, db=0, decode_responses=True)

def get_db_connection():
    return psycopg2.connect(host=DB_HOST, database=DB_NAME, user=DB_USER, password=DB_PASS)

@app.on_event("startup")
def startup():
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("CREATE TABLE IF NOT EXISTS items (id SERIAL PRIMARY KEY, name VARCHAR(100) NOT NULL, price INT NOT NULL);")
    cur.execute("INSERT INTO items (id, name, price) VALUES (1, 'Тестовый товар', 250) ON CONFLICT (id) DO NOTHING;")
    conn.commit()
    cur.close()
    conn.close()

class PriceUpdate(BaseModel):
    price: int

@app.get("/items/{item_id}", summary="Узнать цену товара", description="Ищет товар сначала в быстром кеше Redis, а если там пусто — берёт из базы PostgreSQL.")
def get_item(item_id: int):
    cache_key = f"item:{item_id}"
    try:
        cached = redis_client.get(cache_key)
        if cached:
            logger.info(f"Источник данных: Redis (товар {item_id})")
            return {"Источник": "Кеш Redis", "Товар": json.loads(cached)}
    except redis.RedisError:
        logger.warning("Redis недоступен, идем в базу")

    conn = get_db_connection()
    cur = conn.cursor(cursor_factory=RealDictCursor)
    cur.execute("SELECT id, name, price FROM items WHERE id = %s;", (item_id,))
    item = cur.fetchone()
    cur.close()
    conn.close()

    if not item:
        raise HTTPException(status_code=404, detail="Товар не найден")

    logger.info(f"Источник данных: PostgreSQL (товар {item_id})")
    try:
        redis_client.set(cache_key, json.dumps(dict(item)), ex=300)
    except redis.RedisError:
        pass
    return {"Источник": "База данных PostgreSQL", "Товар": item}

@app.put("/items/{item_id}", summary="Изменить цену товара", description="Обновляет цену в базе данных PostgreSQL и удаляет устаревшую запись из кеша Redis.")
def update_price(item_id: int, data: PriceUpdate):
    conn = get_db_connection()
    cur = conn.cursor(cursor_factory=RealDictCursor)
    cur.execute("UPDATE items SET price = %s WHERE id = %s RETURNING id, name, price;", (data.price, item_id))
    updated = cur.fetchone()
    conn.commit()
    cur.close()
    conn.close()

    if not updated:
        raise HTTPException(status_code=404, detail="Товар не найден")

    try:
        redis_client.delete(f"item:{item_id}")
        logger.info(f"Цена обновлена на {data.price}. Кеш очищен.")
    except redis.RedisError:
        pass
    return {"Сообщение": "Цена успешно обновлена", "Товар": updated}
