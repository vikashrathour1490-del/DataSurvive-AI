ALTER TABLE mood_entries RENAME COLUMN note TO journal;
DELETE FROM mood_entries;
