WITH filled_jobs AS (
    SELECT *
    FROM job j
    WHERE j.status = 'Closed Filled'
    and LENGTH(j.description) > 40
    AND is_deleted = false
  	AND payroll_passthrough = false
  	AND match_ready = true
),
role_count_per_client AS (
    SELECT c.client_id, COUNT(DISTINCT r.name) AS role_count
    FROM filled_jobs j
    INNER JOIN opportunity o ON o.opportunity_id = j.opportunity_id
    INNER JOIN client c ON c.client_id = o.client_id
    INNER JOIN role r ON j.role_id = r.role_id
    WHERE j.status = 'Closed Filled'
    GROUP BY c.client_id
),
company_info AS (
    SELECT
        c.client_id,
        j.job_id,
        c.name AS client_name,
    	j.description,
        j.created_at,
        rc.role_count,
        ROW_NUMBER() OVER (PARTITION BY c.name, r.name ORDER BY j.created_at DESC) AS rn_role,
        ROW_NUMBER() OVER (PARTITION BY c.name ORDER BY j.created_at DESC) AS rn_global
    FROM filled_jobs j
    INNER JOIN opportunity o ON o.opportunity_id = j.opportunity_id
    INNER JOIN client c ON c.client_id = o.client_id
    INNER JOIN role r ON j.role_id = r.role_id
    INNER JOIN role_count_per_client rc ON c.client_id = rc.client_id
),
selected_jobs AS (
    SELECT *
    FROM company_info
    WHERE rn_role = 1 OR rn_global <= 10 - role_count
)
SELECT
    client_id,
    client_name,
    job_id,
    description,
    created_at
FROM selected_jobs
ORDER BY client_id, created_at DESC;