SELECT user_id, rating
FROM rating.season_results
WHERE group_id = %s AND season_number = %s
ORDER BY rating DESC;
