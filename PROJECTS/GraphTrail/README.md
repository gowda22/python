# GraphTrail — Career Skill Navigator

A small graph-database web application built for the Wexa AI take-home assignment.

## What it does

GraphTrail lets a user select skills they already know and explore:

- roles connected to those skills
- companies connected to those roles
- bridge skills that can open paths to additional roles
- searchable skills, roles and companies

The application is intentionally small enough to explain line-by-line in an interview.

## Why a graph database?

This use case is relationship-heavy: a skill can be required by many roles, a role can be offered by many companies, and a user can move through multiple connected skill/role paths.

The important question is not only "which rows match?" but "what can I reach through these relationships?"

For example:

`Python -> Backend Developer -> CloudNova`

and:

`Python -> Data Engineer -> GraphWorks`

A graph makes these traversals explicit and natural. The recommendation query also performs a multi-hop traversal from selected skills to roles and then to companies.

## Data model

```mermaid
graph LR
    S[Skill] -->|REQUIRED_FOR| R[Role]
    R -->|REQUIRES| S
    C[Company] -->|HIRING_FOR| R
```

### Nodes

- `Skill(name, category)`
- `Role(name, description)`
- `Company(name, description)`

### Relationships

- `(:Skill)-[:REQUIRED_FOR]->(:Role)`
- `(:Role)-[:REQUIRES]->(:Skill)`
- `(:Company)-[:HIRING_FOR]->(:Role)`

## Main graph queries

### 1. Multi-hop role discovery

The recommendation endpoint traverses:

`Skill -> Role -> Company`

and aggregates matched skills and connected companies.

### 2. Bridge-skill discovery

It traverses:

`Selected Skill -> Role -> Other Skill`

to find skills that connect the user's current skills to multiple roles.

This type of relationship/path question is a natural fit for a graph database.

## Project structure

```text
graphtrail/
├── app.py
├── seed.py
├── requirements.txt
├── .env.example
├── .gitignore
├── README.md
├── templates/
│   └── index.html
└── static/
    ├── app.js
    └── style.css
```

## Run locally

### 1. Create CognoDB

Create a free CognoDB instance as described in the assignment.

You need:

- Bolt URI
- username: `cognodb`
- generated password

### 2. Create virtual environment

```bash
python -m venv .venv
```

Windows:

```bash
.venv\Scripts\activate
```

macOS/Linux:

```bash
source .venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure secrets

Copy `.env.example` to `.env` and set the CognoDB values.

Do not commit `.env`.

PowerShell:

```powershell
$env:COGNODB_URI="bolt+s://YOUR-INSTANCE-ID.databases.cognodb.cloud"
$env:COGNODB_USER="cognodb"
$env:COGNODB_PASSWORD="YOUR_PASSWORD"
```

macOS/Linux:

```bash
export COGNODB_URI="bolt+s://YOUR-INSTANCE-ID.databases.cognodb.cloud"
export COGNODB_USER="cognodb"
export COGNODB_PASSWORD="YOUR_PASSWORD"
```

### 5. Seed the database

```bash
python seed.py
```

### 6. Start the application

```bash
python app.py
```

Open:

```text
http://localhost:5000
```

## Deployment

A simple deployment path is a Python web service on a free hosting provider.

Build command:

```bash
pip install -r requirements.txt
```

Start command:

```bash
gunicorn app:app
```

Set the same environment variables in the hosting dashboard.

## Assignment checklist

- [x] Graph database application
- [x] Thoughtful graph data model
- [x] Typed relationships and properties
- [x] Seed script
- [x] Multi-hop Cypher traversal
- [x] Relationship-heavy query
- [x] Parameterized Neo4j-driver queries
- [x] Environment variables for secrets
- [x] Functional web UI
- [x] Loading/error/empty handling
- [x] README with model diagram and setup
- [ ] Hosted demo URL
- [ ] Short screen recording
- [ ] GitHub repository URL

## Security

Secrets are read from environment variables. Never commit CognoDB credentials.

## Interview explanation

Be ready to explain:

1. Why the problem is graph-shaped.
2. What each node and relationship means.
3. Why the recommendation query uses a graph traversal.
4. Why all Cypher values are parameters.
5. How the app behaves when CognoDB is unavailable.
6. How you would scale the data model if the dataset became much larger.
