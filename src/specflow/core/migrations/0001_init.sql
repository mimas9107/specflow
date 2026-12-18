-- 0001: 建立帳戶隔離（profiles -> projects -> specs -> spec_versions）核心資料表

CREATE TABLE IF NOT EXISTS profiles (
  id           TEXT PRIMARY KEY,
  slug         TEXT NOT NULL UNIQUE,
  display_name TEXT NOT NULL,
  token_hash   TEXT,
  created_at   TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS projects (
  id             TEXT PRIMARY KEY,
  profile_id     TEXT NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
  slug           TEXT NOT NULL,
  name           TEXT NOT NULL,
  description    TEXT NOT NULL DEFAULT '',
  workspace_path TEXT NOT NULL DEFAULT '',
  created_at     TEXT NOT NULL,
  updated_at     TEXT NOT NULL,
  UNIQUE (profile_id, slug)
);
CREATE INDEX IF NOT EXISTS idx_projects_profile ON projects(profile_id);

CREATE TABLE IF NOT EXISTS specs (
  id              TEXT PRIMARY KEY,
  project_id      TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  slug            TEXT NOT NULL,
  template_id     TEXT NOT NULL,
  stage           TEXT NOT NULL DEFAULT 'init',
  draft_json      TEXT NOT NULL,
  revision        INTEGER NOT NULL DEFAULT 0,
  created_at      TEXT NOT NULL,
  updated_at      TEXT NOT NULL,
  UNIQUE (project_id, slug)
);
CREATE INDEX IF NOT EXISTS idx_specs_project ON specs(project_id);

CREATE TABLE IF NOT EXISTS spec_versions (
  id                  TEXT PRIMARY KEY,
  spec_id             TEXT NOT NULL REFERENCES specs(id) ON DELETE CASCADE,
  version_number      INTEGER NOT NULL,
  kind                TEXT NOT NULL CHECK (kind IN ('init', 'spec')),
  semver              TEXT NOT NULL,
  parent_version_id   TEXT REFERENCES spec_versions(id),
  draft_json          TEXT NOT NULL,
  markdown            TEXT NOT NULL,
  diff_summary_json   TEXT NOT NULL DEFAULT '[]',
  acceptance_json     TEXT NOT NULL DEFAULT '{}',
  acceptance_revision INTEGER NOT NULL DEFAULT 0,
  created_at          TEXT NOT NULL,
  UNIQUE (spec_id, version_number)
);
CREATE INDEX IF NOT EXISTS idx_spec_versions_spec ON spec_versions(spec_id, version_number DESC);
