CREATE TABLE IF NOT EXISTS healthcards (
  report_id UUID PRIMARY KEY,
  user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  crop VARCHAR(60) NOT NULL,
  model_outputs JSONB NOT NULL,
  healthcard JSONB NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS healthcards_user_created_idx
  ON healthcards(user_id, created_at DESC);
