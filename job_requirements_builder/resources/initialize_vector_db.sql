--#CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS skills (
    skill_id UUID PRIMARY KEY,
    canonical_id TEXT NOT NULL,
    recommendable_talent_count INTEGER NOT NULL,
    skill_name TEXT NOT NULL,
    skill_description TEXT NOT NULL,
    embedding VECTOR(768)
);
TRUNCATE skills;

CREATE TABLE IF NOT EXISTS role (
    role_id UUID PRIMARY KEY,
    role_name TEXT NOT NULL,
    role_description TEXT NOT NULL,
    embedding VECTOR(768)
);

TRUNCATE role;

DELETE FROM skills;
DELETE FROM role;