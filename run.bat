@echo off
echo ========================================
echo  ALFA Performance Dashboard
echo ========================================
echo.

:: Check current folder first, then Desktop
if exist "ALFA Working.xlsx" (
    echo Found: ALFA Working.xlsx
    python analyze_v2.py "ALFA Working.xlsx"
) else if exist "Working File for Alfa.xlsx" (
    echo Found: Working File for Alfa.xlsx
    python analyze_v2.py "Working File for Alfa.xlsx"
) else if exist "%USERPROFILE%\Desktop\ALFA Working.xlsx" (
    echo Found on Desktop: ALFA Working.xlsx
    python analyze_v2.py "%USERPROFILE%\Desktop\ALFA Working.xlsx"
) else if exist "%USERPROFILE%\Desktop\Working File for Alfa.xlsx" (
    echo Found on Desktop: Working File for Alfa.xlsx
    python analyze_v2.py "%USERPROFILE%\Desktop\Working File for Alfa.xlsx"
) else (
    echo.
    echo ERROR: Excel file not found!
    echo Place "ALFA Working.xlsx" in this folder or on Desktop.
    pause
    exit /b
)

echo.
echo Opening dashboard in browser...
for %%f in (alfa_dashboard_*.html) do start "" "%%f"
for %%f in (%USERPROFILE%\Desktop\alfa_dashboard_*.html) do start "" "%%f"
echo.
pause
