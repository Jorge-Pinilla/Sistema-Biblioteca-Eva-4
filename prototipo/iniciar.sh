#!/usr/bin/env bash
# Prepara y levanta el prototipo (Linux / macOS)
set -e
cd "$(dirname "$0")"
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
[ -f .env ] || cp .env.example .env
python manage.py makemigrations usuarios catalogo circulacion auditoria incidencias
python manage.py migrate
python manage.py cargar_demo
python manage.py runserver
