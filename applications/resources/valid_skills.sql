SELECT DISTINCT s.skill_id, s.name, s.canonical_id
FROM job j
JOIN job_skill js ON j.job_id = js.job_id
JOIN skill s ON js.skill_id = s.skill_id
WHERE j.status = 'Closed Filled'
and s.deleted_at is null;