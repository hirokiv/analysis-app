# Project: ML Demo & Data Cleansing App

## Overview
Streamlit-based ML demo application with data cleansing functionality.

## Tech Stack
- **Runtime**: Python 3.11+
- **Package Manager**: uv
- **Framework**: Streamlit
- **Database**: Supabase
- **Testing**: pytest

## Directory Structure
```
backend/
├── model_learning.py     # Main ML app (Model Learning)
├── cleansing/            # Data cleansing module
│   ├── lib/              # Business logic
│   │   ├── analysis/     # Issue detection, drift, quality
│   │   ├── data/         # Transforms, recipes, database
│   │   ├── fix/          # Fix recommendations, executor
│   │   └── rules/        # Custom validation rules
│   ├── views/            # UI components
│   └── tests/            # 121 tests
├── ratebook/             # Ratebook optimization (Larrard paper)
│   ├── SPECIFICATION.md  # Implementation spec
│   ├── lib/              # Business logic
│   │   ├── demand_model.py   # Demand model (logistic regression)
│   │   ├── pricing.py        # Pricing engine
│   │   └── optimizer.py      # Optimization engine
│   └── views/            # UI components
├── views/                # ML app pages
├── pages/                # Streamlit multipage
│   ├── 1_cleansing.py
│   └── 2_ratebook.py
└── scripts/              # Utility scripts
```

## Common Commands
```bash
cd backend

# Run app
make run
# or: uv run streamlit run model_learning.py

# Run tests
make test
# or: uv run pytest cleansing/tests/ -v

# Install dependencies
make install
# or: uv sync

# Migration
make migrate-list    # List migrations
make migrate         # Run migrations (requires: supabase link)
make migrate-local   # Local DB migration
```

## Environment Variables
```
SUPABASE_URL=https://your-project.supabase.co
SUPABASE_SERVICE_KEY=your-service-key
```

## Coding Conventions
- Use English for filenames and code
- Japanese is OK for UI labels and comments
- Import from `cleansing.lib` (not submodules directly)
- All tests should pass before committing

## Git Conventions
- No Co-Authored-By in commit messages
- Commit message format: Short summary + bullet points

## Supabase Setup
```bash
supabase login
supabase link --project-ref <project-ref>
```
