@echo off
call venv\Scripts\activate
py -m uvicorn app.main:app --reload