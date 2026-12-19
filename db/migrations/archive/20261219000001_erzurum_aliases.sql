BEGIN;
INSERT INTO archive.team_aliases (canonical_team_id, canonical_name, source, source_team_name, league_code)
SELECT 'tur_erzurumspor', 'Erzurumspor FK', source, alias, 'T1'
FROM unnest(ARRAY['football_data', 'oddspapi', 'the_odds_api']) AS source
CROSS JOIN unnest(ARRAY['Erzurum BB', 'BB Erzurumspor', 'Erzurumspor', 'Erzurumspor FK']) AS alias
ON CONFLICT (source, source_team_name, league_code) DO UPDATE
SET canonical_team_id = EXCLUDED.canonical_team_id, canonical_name = EXCLUDED.canonical_name;
COMMIT;