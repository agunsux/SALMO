-- Cagliari and Venezia keep the same canonical IDs across Serie A/B.
WITH italian_clubs(canonical_team_id, canonical_name, short_name) AS (
    VALUES ('ita_cagliari', 'Cagliari Calcio', 'Cagliari'),
           ('ita_venezia', 'Venezia FC', 'Venezia')
), aliases(canonical_team_id, canonical_name, source, source_team_name, league_code) AS (
    SELECT c.canonical_team_id, c.canonical_name, s.source, a.name, l.league_code
    FROM italian_clubs c
    CROSS JOIN (VALUES ('I1'), ('I2')) l(league_code)
    CROSS JOIN (VALUES ('football_data'), ('oddspapi'), ('the_odds_api')) s(source)
    CROSS JOIN LATERAL (VALUES (c.short_name), (c.canonical_name)) a(name)
    UNION ALL
    SELECT * FROM (VALUES
        ('ita_cagliari', 'Cagliari Calcio', 'understat', 'Cagliari', 'I1'),
        ('ita_venezia', 'Venezia FC', 'understat', 'Venezia', 'I1'),
        ('ita_inter_milan', 'Inter Milan', 'oddspapi', 'Inter Milan', 'I1'),
        ('ita_inter_milan', 'Inter Milan', 'oddspapi', 'FC Internazionale Milano', 'I1'),
        ('ita_inter_milan', 'Inter Milan', 'the_odds_api', 'Inter Milan', 'I1'),
        ('ita_brescia', 'Brescia Calcio', 'football_data', 'Brescia', 'I1'),
        ('ita_chievo', 'Chievo Verona', 'football_data', 'Chievo', 'I1'),
        ('ita_spal', 'SPAL', 'football_data', 'Spal', 'I1'),
        -- Preserve deterministic settlement across the known Turkish provider variants.
        ('tur_besiktas', 'Besiktas', 'football_data', 'Besiktas', 'T1'),
        ('tur_besiktas', 'Besiktas', 'the_odds_api', 'Beşiktaş JK', 'T1'),
        ('tur_galatasaray', 'Galatasaray', 'football_data', 'Galatasaray', 'T1'),
        ('tur_galatasaray', 'Galatasaray', 'the_odds_api', 'Galatasaray SK', 'T1')
    ) AS additional_aliases
)
INSERT INTO archive.team_aliases AS existing
    (canonical_team_id, canonical_name, source, source_team_name, league_code)
SELECT canonical_team_id, canonical_name, source, source_team_name, league_code FROM aliases
ON CONFLICT (source, source_team_name, league_code) DO UPDATE SET
    canonical_team_id = EXCLUDED.canonical_team_id,
    canonical_name = EXCLUDED.canonical_name
WHERE (existing.canonical_team_id, existing.canonical_name)
      IS DISTINCT FROM (EXCLUDED.canonical_team_id, EXCLUDED.canonical_name);