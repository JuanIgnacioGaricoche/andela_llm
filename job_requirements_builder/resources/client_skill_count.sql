WITH filled_jobs as (
	select *
	from job j
	where j.status = 'Closed Filled'
),
skill_list AS (
  SELECT
    j.job_id,
    ARRAY_AGG(s.name ORDER BY s.name) AS skill_names
  FROM filled_jobs j
  JOIN job_skill js ON j.job_id = js.job_id
  JOIN skill s ON js.skill_id = s.skill_id
  GROUP BY j.job_id
),
company_info AS (
  SELECT c.client_id, c.name as client_name, j.job_id, r.name as role_name, sl.skill_names
  FROM job j
  INNER JOIN opportunity o ON o.opportunity_id = j.opportunity_id
  INNER JOIN client c ON c.client_id = o.client_id
  INNER JOIN role r ON j.role_id = r.role_id
  INNER JOIN skill_list as sl ON j.job_id = sl.job_id
  WHERE r.is_v2
  ORDER BY j.created_at DESC
),
unnested_company_info AS (
    SELECT
        client_id,
        job_id,
        client_name,
        role_name,
        skill_name
    FROM company_info, UNNEST(skill_names) AS skill_name
)
SELECT
    client_id,
    client_name,
    role_name,
    skill_name,
    COUNT(job_id) AS jobs_with_skill,
    SUM(COUNT(job_id)) OVER (PARTITION BY client_id, client_name) AS total_jobs
FROM unnested_company_info
GROUP BY client_id, client_name, skill_name, role_name
ORDER BY
    SUM(COUNT(job_id)) OVER (PARTITION BY client_id) DESC,
    SUM(COUNT(job_id)) OVER (PARTITION BY client_id, client_name) DESC,
    COUNT(job_id) DESC;