SELECT ms.skill_id, ms."name", ms.canonical_id, count(mt2.talent_id) as talent_skill_count FROM myandela_skill ms
left join myandela_talentskill mt 
on mt.skill_id = ms.skill_id 
left join myandela_talent mt2 
on mt2.talent_id = mt.talent_id 
where mt2.certification_status = 'CERTIFIED' and ms.deleted = false
group by ms.skill_id , ms."name", ms.canonical_id;