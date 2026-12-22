import os
from flask import Flask, jsonify, render_template, request
from neo4j import GraphDatabase

app = Flask(__name__)

URI = os.getenv("COGNODB_URI")
USER = os.getenv("COGNODB_USER", "cognodb")
PASSWORD = os.getenv("COGNODB_PASSWORD")

driver = None
if URI and PASSWORD:
    driver = GraphDatabase.driver(URI, auth=(USER, PASSWORD))


def run_query(query, params=None):
    if driver is None:
        raise RuntimeError("Database is not configured. Set COGNODB_URI and COGNODB_PASSWORD.")
    with driver.session() as session:
        return session.run(query, params or {}).data()


@app.get("/")
def index():
    return render_template("index.html")


@app.get("/api/health")
def health():
    try:
        rows = run_query("RETURN 1 AS ok")
        return jsonify({"ok": rows[0]["ok"] == 1})
    except Exception as exc:
        return jsonify({"ok": False, "error": str(exc)}), 503


@app.get("/api/skills")
def skills():
    try:
        rows = run_query("""
            MATCH (s:Skill)
            RETURN s.name AS name, s.category AS category
            ORDER BY s.category, s.name
        """)
        return jsonify(rows)
    except Exception as exc:
        return jsonify({"error": str(exc)}), 503


@app.get("/api/search")
def search():
    q = request.args.get("q", "").strip()
    if not q:
        return jsonify({"roles": [], "companies": [], "skills": []})

    try:
        rows = run_query("""
            CALL {
                MATCH (r:Role)
                WHERE toLower(r.name) CONTAINS toLower($q)
                RETURN 'role' AS type, r.name AS name, r.description AS description
                LIMIT 10
            }
            UNION ALL
            CALL {
                MATCH (c:Company)
                WHERE toLower(c.name) CONTAINS toLower($q)
                RETURN 'company' AS type, c.name AS name, c.description AS description
                LIMIT 10
            }
            UNION ALL
            CALL {
                MATCH (s:Skill)
                WHERE toLower(s.name) CONTAINS toLower($q)
                RETURN 'skill' AS type, s.name AS name, s.category AS description
                LIMIT 10
            }
            RETURN type, name, description
            ORDER BY type, name
        """, {"q": q})
        return jsonify(rows)
    except Exception as exc:
        return jsonify({"error": str(exc)}), 503


@app.post("/api/recommend")
def recommend():
    payload = request.get_json(silent=True) or {}
    selected = payload.get("skills", [])

    if not isinstance(selected, list):
        return jsonify({"error": "skills must be a list"}), 400

    try:
        # Multi-hop traversal: selected Skill -> Role -> Company.
        rows = run_query("""
            MATCH (s:Skill)-[:REQUIRED_FOR]->(r:Role)
            WHERE s.name IN $skills
            WITH r, count(DISTINCT s) AS matchedSkills
            OPTIONAL MATCH (r)<-[:HIRING_FOR]-(c:Company)
            OPTIONAL MATCH (r)-[:REQUIRES]->(missing:Skill)
            WITH r, matchedSkills,
                 collect(DISTINCT c.name) AS companies,
                 collect(DISTINCT missing.name) AS requiredSkills
            RETURN r.name AS role,
                   r.description AS description,
                   matchedSkills,
                   companies,
                   requiredSkills
            ORDER BY matchedSkills DESC, role
            LIMIT 12
        """, {"skills": selected})

        # Find bridge skills: skills that connect selected skills to other roles.
        bridges = run_query("""
            MATCH (s:Skill)-[:REQUIRED_FOR]->(r:Role)-[:REQUIRES]->(bridge:Skill)
            WHERE s.name IN $skills AND NOT bridge.name IN $skills
            RETURN bridge.name AS skill, count(DISTINCT r) AS roleCount
            ORDER BY roleCount DESC, skill
            LIMIT 8
        """, {"skills": selected})

        return jsonify({"roles": rows, "bridgeSkills": bridges})
    except Exception as exc:
        return jsonify({"error": str(exc)}), 503


@app.get("/api/role/<name>")
def role_detail(name):
    try:
        rows = run_query("""
            MATCH (r:Role {name: $name})
            OPTIONAL MATCH (r)-[:REQUIRES]->(s:Skill)
            OPTIONAL MATCH (r)<-[:HIRING_FOR]-(c:Company)
            RETURN r.name AS role,
                   r.description AS description,
                   collect(DISTINCT s.name) AS skills,
                   collect(DISTINCT c.name) AS companies
        """, {"name": name})
        if not rows:
            return jsonify({"error": "Role not found"}), 404
        return jsonify(rows[0])
    except Exception as exc:
        return jsonify({"error": str(exc)}), 503


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "5000")), debug=False)
