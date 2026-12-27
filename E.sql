ALTER TABLE mood_entries RENAME COLUMN note TO journal;
UPDATE mood_entries SET user_id=-1;
