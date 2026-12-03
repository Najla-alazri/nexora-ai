@echo off
cd /d "%~dp0"
.venv\Scripts\python.exe -m scripts.run_full_benchmark
