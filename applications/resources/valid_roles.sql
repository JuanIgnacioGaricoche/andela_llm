select role_id, name as role_name
from role
where deleted_at is null;