ALTER TABLE mood_entries RENAME COLUMN note TO journal;
UPDATE mood_entries SET created_at=created_at/1000;
