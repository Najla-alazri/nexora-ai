@echo off
cd /d "%~dp0"
set NEXORA_LOCAL_DATA=1
.venv\Scripts\python.exe -m streamlit run app.py --server.address 127.0.0.1
