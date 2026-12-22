import os
from neo4j import GraphDatabase

URI = os.getenv("COGNODB_URI")
USER = os.getenv("COGNODB_USER", "cognodb")
PASSWORD = os.getenv("COGNODB_PASSWORD")

if not URI or not PASSWORD:
    raise SystemExit("Set COGNODB_URI and COGNODB_PASSWORD first.")

driver = GraphDatabase.driver(URI, auth=(USER, PASSWORD))

skills = [
    ("Python", "Programming"), ("SQL", "Database"), ("Git", "DevOps"),
    ("Docker", "DevOps"), ("Linux", "Systems"), ("AWS", "Cloud"),
    ("Java", "Programming"), ("JavaScript", "Programming"),
    ("React", "Frontend"), ("FastAPI", "Backend"), ("Flask", "Backend"),
    ("Neo4j", "Graph"), ("Cypher", "Graph"), ("Pandas", "Data"),
    ("TensorFlow", "AI/ML"), ("Machine Learning", "AI/ML"),
    ("REST APIs", "Backend"), ("Testing", "Engineering")
]

roles = [
    ("Backend Developer", "Builds APIs and server-side applications."),
    ("Data Analyst", "Turns business data into useful insights and reports."),
    ("Data Engineer", "Builds reliable pipelines and data platforms."),
    ("ML Engineer", "Builds and deploys machine-learning systems."),
    ("Cloud Engineer", "Automates and operates cloud infrastructure."),
    ("Full Stack Developer", "Builds end-to-end web applications.")
]

companies = [
    ("Acme Analytics", "Analytics and data products."),
    ("CloudNova", "Cloud infrastructure and developer platforms."),
    ("GraphWorks", "Graph-powered enterprise software."),
    ("FinEdge", "Financial technology products."),
    ("HealthGrid", "Digital health technology.")
]

required = {
    "Backend Developer": ["Python", "REST APIs", "SQL", "Git", "Testing", "FastAPI"],
    "Data Analyst": ["Python", "SQL", "Pandas", "Git"],
    "Data Engineer": ["Python", "SQL", "Git", "Docker", "Linux", "AWS"],
    "ML Engineer": ["Python", "Machine Learning", "TensorFlow", "Pandas", "Docker", "Git"],
    "Cloud Engineer": ["Linux", "AWS", "Docker", "Git", "Python"],
    "Full Stack Developer": ["JavaScript", "React", "REST APIs", "Git", "SQL", "Testing"],
}

hiring = {
    "Acme Analytics": ["Data Analyst", "Data Engineer"],
    "CloudNova": ["Cloud Engineer", "Backend Developer"],
    "GraphWorks": ["Backend Developer", "Data Engineer"],
    "FinEdge": ["Backend Developer", "Full Stack Developer", "Data Analyst"],
    "HealthGrid": ["ML Engineer", "Full Stack Developer"],
}

def seed(tx):
    tx.run("MATCH (n) DETACH DELETE n")

    for name, category in skills:
        tx.run("CREATE (:Skill {name:$name, category:$category})",
               name=name, category=category)

    for name, description in roles:
        tx.run("CREATE (:Role {name:$name, description:$description})",
               name=name, description=description)

    for name, description in companies:
        tx.run("CREATE (:Company {name:$name, description:$description})",
               name=name, description=description)

    for role, skill_names in required.items():
        for skill in skill_names:
            tx.run("""
                MATCH (r:Role {name:$role}), (s:Skill {name:$skill})
                CREATE (s)-[:REQUIRED_FOR]->(r)
                CREATE (r)-[:REQUIRES]->(s)
            """, role=role, skill=skill)

    for company, role_names in hiring.items():
        for role in role_names:
            tx.run("""
                MATCH (c:Company {name:$company}), (r:Role {name:$role})
                CREATE (c)-[:HIRING_FOR]->(r)
            """, company=company, role=role)

with driver.session() as session:
    session.execute_write(seed)

driver.close()
print("Seed complete.")
