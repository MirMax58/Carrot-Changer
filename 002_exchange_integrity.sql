-- Carrot Changer: узгодження заявок та угод.
-- Одна заявка може містити лише одну запропоновану річ.
-- Додаткові старі позиції зберігаються в архіві.

BEGIN;

-- 1. Архів додаткових позицій старих заявок
CREATE TABLE IF NOT EXISTS request_items_archive (
    request_id INTEGER NOT NULL,
    item_id INTEGER NOT NULL,
    archived_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    PRIMARY KEY (request_id, item_id)
);

-- 2. Переносимо додаткові позиції в архів
WITH ranked AS (
    SELECT
        request_id,
        item_id,
        ROW_NUMBER() OVER (
            PARTITION BY request_id
            ORDER BY item_id
        ) AS rn
    FROM request_items
)
INSERT INTO request_items_archive (request_id, item_id)
SELECT request_id, item_id
FROM ranked
WHERE rn > 1
ON CONFLICT (request_id, item_id) DO NOTHING;

-- 3. Залишаємо одну позицію на кожну заявку
WITH ranked AS (
    SELECT
        ctid,
        ROW_NUMBER() OVER (
            PARTITION BY request_id
            ORDER BY item_id
        ) AS rn
    FROM request_items
)
DELETE FROM request_items
WHERE ctid IN (
    SELECT ctid
    FROM ranked
    WHERE rn > 1
);

-- 4. Забороняємо додавати декілька позицій до однієї заявки
CREATE UNIQUE INDEX IF NOT EXISTS
    uq_request_items_request_id
ON request_items(request_id);

-- 5. Узгоджуємо статуси прийнятих заявок та угод
UPDATE deals d
SET status = 'in_progress'
FROM exchange_requests er
WHERE d.request_id = er.request_id
  AND er.status = 'accepted'
  AND d.status = 'pending';

COMMIT;
