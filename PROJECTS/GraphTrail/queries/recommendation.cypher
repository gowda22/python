// Multi-hop: Skill -> Role -> Company
MATCH (s:Skill)-[:REQUIRED_FOR]->(r:Role)
WHERE s.name IN $skills
WITH r, count(DISTINCT s) AS matchedSkills
OPTIONAL MATCH (r)<-[:HIRING_FOR]-(c:Company)
RETURN r.name AS role,
       r.description AS description,
       matchedSkills,
       collect(DISTINCT c.name) AS companies
ORDER BY matchedSkills DESC
LIMIT 12;
