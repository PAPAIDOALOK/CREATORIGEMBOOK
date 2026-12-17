@echo off
rem Instala o gerador local (SDXL + Lightning): PyTorch para placa NVIDIA, as bibliotecas e os modelos (~7 GB).
rem Pode rodar de novo quantas vezes precisar: o que ja foi instalado ou baixado nao baixa outra vez.
cd /d "%~dp0"
echo.
echo === 1/4 PyTorch para placa NVIDIA (CUDA 12.6) ===
venv\Scripts\python.exe -m pip install torch --index-url https://download.pytorch.org/whl/cu126 || goto erro
echo.
echo === 2/4 Bibliotecas do gerador ===
venv\Scripts\python.exe -m pip install -r requirements-local.txt || goto erro
echo.
echo === 3/4 Modelos (SDXL base + SDXL-Lightning) ===
venv\Scripts\python.exe -X utf8 baixar_modelos.py || goto erro
echo.
echo === 4/4 Conferencia ===
venv\Scripts\python.exe -X utf8 coloring_book_generator.py --check-local || goto erro
echo.
echo Pronto! Reiniciando a interface com o gerador local...
call reiniciar-interface.bat
echo A interface foi reiniciada numa janela nova (http://127.0.0.1:5000).
pause
exit /b 0
:erro
echo.
echo Algo deu errado acima. Copie a mensagem e mande para o Claude.
pause
exit /b 1
