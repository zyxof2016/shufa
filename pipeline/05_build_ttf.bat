@echo off
REM ============================================================
REM Step 5: Build TTF Font
REM ============================================================

echo.
echo ================================================================
echo  Step 5: Build TTF Font
echo ================================================================
echo.

REM --- Configuration ---
set SVG_DIR=pipeline_data\svg
set OUTPUT=pipeline_data\ou_ti_ai.ttf
set FONT_NAME=OuTiAI
set FAMILY_NAME=Ou Ti AI
set UPM=1000

python pipeline/ttf_builder.py ^
    --svg-dir "%SVG_DIR%" ^
    --output "%OUTPUT%" ^
    --manifest "%SVG_DIR%\vector_manifest.json" ^
    --font-name "%FONT_NAME%" ^
    --family-name "%FAMILY_NAME%" ^
    --upem %UPM%

echo.
echo ================================================================
echo  Done! Font file: %OUTPUT%
echo.
echo  To install: Right-click %OUTPUT% -> Install
echo  Or copy to: C:\Windows\Fonts\
echo ================================================================
pause
