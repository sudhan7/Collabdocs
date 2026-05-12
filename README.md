# CollabDocs API

A collaborative documents platform API built with Django REST Framework.

## Features

- User registration & JWT authentication
- Workspaces with role-based access (admin / editor / viewer)
- Documents with automatic versioning
- Threaded comments
- Tags with M2M relationship to documents
- Audit log via Django signals
- Request logging middleware
- PostgreSQL backend

## Requirements

- Python 3.11 (via conda)
- PostgreSQL 14+

## Setup

### 1. Create the conda environment

```bash
conda env create --prefix ./env python=3.11
conda activate ./env
pip install -r requirements.txt
```

### 2. Configure the database

Copy `.env.example` to `.env` and fill in your PostgreSQL credentials:

```bash
cp .env.example .env
```

Create the database:

```sql
CREATE DATABASE collabdocs;
```

### 3. Apply migrations

```bash
python manage.py migrate
```

### 4. Run the development server

```bash
python manage.py runserver
```

The API will be available at `http://localhost:8000/api/`.

Interactive Swagger docs: `http://localhost:8000/swagger/`

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/users/register/` | Register a new user |
| POST | `/api/token/` | Login (get JWT tokens) |
| POST | `/api/token/refresh/` | Refresh access token |
| GET/PATCH | `/api/users/me/` | Get or update own profile |
| GET/POST | `/api/workspaces/` | List or create workspaces |
| GET/PUT/DELETE | `/api/workspaces/{id}/` | Retrieve, update, delete workspace |
| GET | `/api/workspaces/{id}/members/` | List workspace members |
| POST | `/api/workspaces/{id}/members/add/` | Add member to workspace |
| DELETE | `/api/workspaces/{id}/members/remove/` | Remove member from workspace |
| GET | `/api/workspaces/{id}/stats/` | Workspace statistics |
| GET/POST | `/api/documents/` | List or create documents |
| GET/PUT/DELETE | `/api/documents/{id}/` | Retrieve, update, delete document |
| GET | `/api/documents/{id}/versions/` | List document versions |
| GET | `/api/documents/{id}/summary/` | Document summary |
| POST/DELETE | `/api/documents/{id}/tags/` | Add or remove tags |
| GET/POST | `/api/comments/` | List or create comments |
| GET/PUT/DELETE | `/api/comments/{id}/` | Retrieve, update, delete comment |
| GET/POST | `/api/tags/` | List or create tags |
| GET | `/api/tags/{id}/documents/` | Documents with this tag |
| GET | `/api/audit-logs/` | List audit logs |

## Running tests

```bash
python manage.py test
```

## Postman Collection

Import `collabdocs.postman_collection.json` from the repository root into Postman. Set the `base_url` environment variable to `http://localhost:8000`.
