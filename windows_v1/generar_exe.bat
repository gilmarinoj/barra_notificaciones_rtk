@echo off
setlocal
title Generador de GeminiDash EXE

echo ======================================================
echo    Generador de GeminiDash para Windows (Pro)
echo ======================================================
echo.

:: 1. Verificar Python
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo [ERROR] Python no esta instalado o no esta en el PATH.
    echo Por favor, instala Python desde python.org y vuelve a intentarlo.
    pause
    exit /b
)

:: 2. Instalar dependencias
echo [1/4] Instalando librerias necesarias...
python -m pip install --upgrade pip >nul
python -m pip install pystray pillow psutil pyinstaller >nul
if %errorlevel% neq 0 (
    echo [ERROR] No se pudieron instalar las librerias. Revisa tu conexion.
    pause
    exit /b
)

:: 3. Generar Icono (.ico)
echo [2/4] Creando icono profesional...
python -c "from PIL import Image, ImageDraw; img = Image.new('RGBA', (64, 64), (255, 255, 255, 0)); d = ImageDraw.Draw(img); coords = [(32, 4), (40, 24), (60, 32), (40, 40), (32, 60), (24, 40), (4, 32), (24, 24)]; d.polygon(coords, fill='#4285F4'); img.save('gemini.ico')"
if not exist gemini.ico (
    echo [ERROR] No se pudo crear el archivo gemini.ico.
    pause
    exit /b
)

:: 4. Compilar EXE
echo [3/4] Compilando ejecutable (esto puede tardar un minuto)...
:: --onefile: Un solo archivo .exe
:: --noconsole: No abre ventana de terminal al ejecutar
:: --icon: Usa el icono generado
:: --name: Nombre del archivo final
python -m PyInstaller --onefile --noconsole --icon=gemini.ico --name=GeminiDash gemini_win.pyw
if %errorlevel% neq 0 (
    echo [ERROR] Fallo la compilacion con PyInstaller.
    pause
    exit /b
)

:: 5. Limpieza
echo [4/4] Limpiando archivos temporales...
if exist dist\GeminiDash.exe (
    move /y dist\GeminiDash.exe .\GeminiDash.exe >nul
)
rd /s /q build >nul
rd /s /q dist >nul
del /q GeminiDash.spec >nul

echo.
echo ======================================================
echo    RECURSO CREADO: GeminiDash.exe
echo ======================================================
echo El ejecutable ya esta listo en esta misma carpeta.
echo Puedes copiarlo a cualquier parte de tu PC.
echo.
pause
exit /b
