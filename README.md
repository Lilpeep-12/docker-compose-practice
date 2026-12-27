# Каталог товаров (Docker Compose)

## Схема архитектуры
```text
[Клиент] ---> [App (FastAPI :8000)] ---> [Redis (Кеш)]
                      |
                      v
            [PostgreSQL (БД)] ---> [Volume: postgres_data]
```

## Запуск проекта
1. Скопируйте шаблон переменных окружения:
   ```bash
   cp .env.example .env
   ```
2. Запустите все сервисы одной командой:
   ```bash
   docker compose up -d --build
   ```

## Команды для проверки
1. Получить товар (1-й запрос — из PostgreSQL, 2-й — из Redis):
   ```powershell
   Invoke-RestMethod http://localhost:8000/items/1
   ```
2. Обновить цену товара на 280 рублей (сброс кеша):
   ```powershell
   Invoke-RestMethod -Method Put -Uri http://localhost:8000/items/1 -ContentType "application/json" -Body '{"price": 280}'
   ```
3. Посмотреть журнал (логи) приложения:
   ```powershell
   docker compose logs app
   ```
4. Проверить сохранность данных после пересоздания контейнеров:
   ```powershell
   docker compose down
   docker compose up -d
   Invoke-RestMethod http://localhost:8000/items/1
   ```
