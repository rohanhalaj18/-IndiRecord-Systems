#!/usr/bin/env bash
set -e
echo "=== Land Record Digitization — Stage 0 Setup ==="

if [ ! -f .env ]; then
  cp .env.example .env
  echo "Created .env"
fi

echo "Setting up backend..."
cd backend
if [ ! -d .venv ]; then
  python3 -m venv .venv
fi
source .venv/bin/activate
pip install -r requirements.txt
cd ..

echo "Setting up frontend..."
cd frontend
npm install
cd ..

echo "Done. Run: docker compose up --build"
