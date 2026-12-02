SELECT id, kind, status FROM asset ORDER BY id;
SELECT status, count(*) FROM asset GROUP BY status;
SELECT a.id, m.note FROM maintenance m JOIN asset a ON a.id=m.asset_id;
