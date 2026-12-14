@echo off
REM Prepara y levanta el prototipo (Windows)
cd /d %~dp0
python -m venv .venv
call .venv\Scripts\activate
pip install -r requirements.txt
if not exist .env copy .env.example .env
python manage.py makemigrations usuarios catalogo circulacion auditoria incidencias
python manage.py migrate
python manage.py cargar_demo
python manage.py runserver
