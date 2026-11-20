-- Запусти цей файл один раз у pgAdmin для бази exchange_platform_db.
-- Скрипт не видаляє товари, заявки, повідомлення чи угоди.

ALTER TABLE items
    ADD COLUMN IF NOT EXISTS image_path VARCHAR(255),
    ADD COLUMN IF NOT EXISTS is_deleted BOOLEAN NOT NULL DEFAULT FALSE;

-- Старі товари, які вже були позначені недоступними, залишаються прихованими.
UPDATE items
SET is_deleted = TRUE
WHERE is_available = FALSE AND is_deleted = FALSE;

ALTER TABLE deals
    ADD COLUMN IF NOT EXISTS sender_confirmed BOOLEAN NOT NULL DEFAULT FALSE,
    ADD COLUMN IF NOT EXISTS receiver_confirmed BOOLEAN NOT NULL DEFAULT FALSE,
    ADD COLUMN IF NOT EXISTS requested_item_title_snapshot TEXT,
    ADD COLUMN IF NOT EXISTS requested_item_image_snapshot TEXT,
    ADD COLUMN IF NOT EXISTS offered_item_title_snapshot TEXT,
    ADD COLUMN IF NOT EXISTS offered_item_image_snapshot TEXT,
    ADD COLUMN IF NOT EXISTS completed_at TIMESTAMP WITHOUT TIME ZONE;
