// Relationship-heavy path query:
// current Skill -> Role -> another Skill
MATCH (s:Skill)-[:REQUIRED_FOR]->(r:Role)-[:REQUIRES]->(bridge:Skill)
WHERE s.name IN $skills
  AND NOT bridge.name IN $skills
RETURN bridge.name AS skill,
       count(DISTINCT r) AS roleCount
ORDER BY roleCount DESC, skill
LIMIT 8;
