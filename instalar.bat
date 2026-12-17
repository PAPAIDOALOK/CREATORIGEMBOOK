@echo off
rem Instalacao completa do CREATORIGEMBOOK no Windows (rode uma vez; pode rodar de novo sem problema).
rem 1) cria o ambiente Python  2) instala as bibliotecas  3) instala o gerador local e os modelos  4) abre a interface
cd /d "%~dp0"
echo.
echo === CREATORIGEMBOOK: instalacao ===
py -3.12 --version >nul 2>&1
if errorlevel 1 (
  echo.
  echo Python 3.12 nao encontrado.
  echo Instale em https://www.python.org/downloads/release/python-3120/ marcando "Add python.exe to PATH"
  echo e rode este instalar.bat de novo.
  pause
  exit /b 1
)
if not exist "venv\Scripts\python.exe" (
  echo Criando o ambiente Python em venv\ ...
  py -3.12 -m venv venv || goto erro
)
echo.
echo === Bibliotecas do gerador e da interface ===
venv\Scripts\python.exe -m pip install --upgrade pip || goto erro
venv\Scripts\python.exe -m pip install -r requirements.txt -r requirements-ui.txt || goto erro
echo.
echo === Gerador local (PyTorch e modelos, cerca de 7 GB) ===
call instalar-gerador-local.bat
exit /b %errorlevel%
:erro
echo.
echo Algo deu errado acima. Copie a mensagem e mande para o Claude.
pause
exit /b 1
