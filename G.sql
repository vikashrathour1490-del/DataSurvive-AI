ALTER TABLE mood_entries RENAME COLUMN note TO journal;
UPDATE mood_entries SET journal=journal;
