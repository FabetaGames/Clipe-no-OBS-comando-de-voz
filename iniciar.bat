@echo off
cd /d "%~dp0"
if not exist .venv (
    echo Preparando o ambiente - so na primeira vez...
    py -3 -m venv .venv || python -m venv .venv
    call .venv\Scripts\activate
    python -m pip install -q -r requirements.txt
) else (
    call .venv\Scripts\activate
)
python clipa_isso.py %*
pause
