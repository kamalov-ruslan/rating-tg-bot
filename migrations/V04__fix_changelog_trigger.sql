-- Fix: ratings_changelog trigger was using wrong sequence
-- This caused increment conflicts when UPDATE was called (during end_season)

-- Drop the problematic trigger
DROP TRIGGER IF EXISTS ratings_changelog_on_update_trigger ON rating.ratings_changelog;

-- Drop the unused sequence
DROP SEQUENCE IF EXISTS rating.ratings_changelog_seq;

-- Reset the correct sequence to avoid conflicts from past trigger executions
SELECT setval(
    'rating.ratings_changelog_increment_seq',
    (SELECT COALESCE(MAX(increment), 0) + 1 FROM rating.ratings_changelog),
    false
);
