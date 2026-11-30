ALTER TABLE app_users ADD COLUMN IF NOT EXISTS deleted_at timestamptz;
DO $$ BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname='deleted_user_inactive') THEN
    ALTER TABLE app_users ADD CONSTRAINT deleted_user_inactive CHECK (deleted_at IS NULL OR NOT active);
  END IF;
END $$;
