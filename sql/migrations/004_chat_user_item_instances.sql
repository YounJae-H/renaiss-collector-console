CREATE TABLE IF NOT EXISTS public.chat_user_item_instances (
    id BIGSERIAL PRIMARY KEY,
    chat_id BIGINT NOT NULL,
    user_id BIGINT NOT NULL,
    item_name TEXT NOT NULL,
    bonus_chance INTEGER,
    expires_at TIMESTAMPTZ NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_chat_user_item_instances_active
ON public.chat_user_item_instances (chat_id, user_id, item_name, expires_at);

INSERT INTO public.chat_user_item_instances (chat_id, user_id, item_name, bonus_chance, expires_at, created_at, updated_at)
SELECT old.chat_id, old.user_id, old.item_name, old.bonus_chance, old.expires_at, NOW(), old.updated_at
FROM public.chat_user_items old
WHERE old.expires_at > NOW()
  AND NOT EXISTS (
      SELECT 1
      FROM public.chat_user_item_instances newer
      WHERE newer.chat_id = old.chat_id
        AND newer.user_id = old.user_id
        AND newer.item_name = old.item_name
        AND COALESCE(newer.bonus_chance, -1) = COALESCE(old.bonus_chance, -1)
        AND newer.expires_at = old.expires_at
  );
