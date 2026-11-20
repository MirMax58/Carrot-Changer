-- Carrot Changer: photo, soft-delete та історія обмінів.
-- Виконати один раз у pgAdmin -> exchange_platform_db -> Query Tool.

ALTER TABLE items
    ADD COLUMN IF NOT EXISTS image_path VARCHAR(255),
    ADD COLUMN IF NOT EXISTS is_deleted BOOLEAN NOT NULL DEFAULT FALSE;

ALTER TABLE deals
    ADD COLUMN IF NOT EXISTS sender_confirmed BOOLEAN NOT NULL DEFAULT FALSE,
    ADD COLUMN IF NOT EXISTS receiver_confirmed BOOLEAN NOT NULL DEFAULT FALSE,
    ADD COLUMN IF NOT EXISTS requested_item_title_snapshot VARCHAR(150),
    ADD COLUMN IF NOT EXISTS requested_item_image_snapshot VARCHAR(255),
    ADD COLUMN IF NOT EXISTS offered_item_title_snapshot VARCHAR(150),
    ADD COLUMN IF NOT EXISTS offered_item_image_snapshot VARCHAR(255);

-- Наповнюємо знімки для старих угод, не видаляючи їх.
UPDATE deals d
SET requested_item_title_snapshot = COALESCE(d.requested_item_title_snapshot, wanted.title),
    requested_item_image_snapshot = COALESCE(d.requested_item_image_snapshot, wanted.image_path),
    offered_item_title_snapshot = COALESCE(d.offered_item_title_snapshot, offered.title),
    offered_item_image_snapshot = COALESCE(d.offered_item_image_snapshot, offered.image_path)
FROM exchange_requests er
JOIN items wanted ON wanted.item_id = er.requested_item_id
LEFT JOIN LATERAL (
    SELECT i.title, i.image_path
    FROM request_items ri
    JOIN items i ON i.item_id = ri.item_id
    WHERE ri.request_id = er.request_id
    ORDER BY i.item_id
    LIMIT 1
) offered ON TRUE
WHERE d.request_id = er.request_id;

CREATE INDEX IF NOT EXISTS idx_items_active_catalog
    ON items (is_available, is_deleted, created_at DESC);

-- Не змінюємо is_available автоматично: старі FALSE можуть означати
-- як приховані демо-товари, так і товари, які користувач видалив.
