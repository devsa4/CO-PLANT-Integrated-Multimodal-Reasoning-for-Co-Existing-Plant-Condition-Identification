CREATE TABLE IF NOT EXISTS community_reports (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  crop VARCHAR(40) NOT NULL,
  issue VARCHAR(120) NOT NULL,
  field_status VARCHAR(24) NOT NULL DEFAULT 'needs_attention'
    CHECK (field_status IN ('needs_attention', 'monitoring', 'recovering')),
  details VARCHAR(600) NOT NULL,
  area_name VARCHAR(100) NOT NULL,
  location GEOGRAPHY(POINT, 4326) NOT NULL,
  show_name BOOLEAN NOT NULL DEFAULT FALSE,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS community_reports_location_idx ON community_reports USING GIST (location);
CREATE INDEX IF NOT EXISTS community_reports_created_idx ON community_reports(created_at DESC);
CREATE INDEX IF NOT EXISTS community_reports_crop_idx ON community_reports(crop, created_at DESC);
