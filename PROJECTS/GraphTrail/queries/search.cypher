// Parameterized search across graph node types.
CALL {
    MATCH (r:Role)
    WHERE toLower(r.name) CONTAINS toLower($q)
    RETURN 'role' AS type, r.name AS name
    LIMIT 10
}
UNION ALL
CALL {
    MATCH (c:Company)
    WHERE toLower(c.name) CONTAINS toLower($q)
    RETURN 'company' AS type, c.name AS name
    LIMIT 10
}
UNION ALL
CALL {
    MATCH (s:Skill)
    WHERE toLower(s.name) CONTAINS toLower($q)
    RETURN 'skill' AS type, s.name AS name
    LIMIT 10
}
RETURN type, name;
