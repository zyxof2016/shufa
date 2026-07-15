@echo off
REM ============================================================
REM Step 1: Prepare Training Data
REM ============================================================
REM
REM This script extracts characters from stele rubbings and
REM creates paired training data (source + target style).
REM
REM Before running:
REM 1. Place stele rubbing images in: pipeline_data/rubbings/
REM 2. Have a source font ready (simsun.ttc or similar)
REM ============================================================

echo.
echo ================================================================
echo  Step 1: Prepare Training Data
echo ================================================================
echo.

REM --- Configuration ---
set SOURCE_FONT=C:\Windows\Fonts\simsun.ttc
set RUBBINGS_DIR=pipeline_data\rubbings
set OUTPUT_DIR=pipeline_data\dataset
set IMG_SIZE=128
set MAX_PAIRS=200

REM --- Step 1a: Extract characters from rubbings ---
echo [1a] Extracting characters from stele rubbings...
for %%f in (%RUBBINGS_DIR%\*.jpg %RUBBINGS_DIR%\*.png) do (
    echo   Processing: %%f
    python pipeline/data_prep.py extract "%%f" -o pipeline_data/extracted --rows 4 --cols 5
)

echo.
echo [1b] Rendering source characters...
python pipeline/data_prep.py render-source --source-font "%SOURCE_FONT%" -o "%OUTPUT_DIR%" --img-size %IMG_SIZE% --count %MAX_PAIRS%

echo.
echo ================================================================
echo  Done! Next: Label the extracted images (create char_map.json)
echo  Then run Step 2 to build paired training data.
echo ================================================================
echo.
echo  IMPORTANT: Before Step 2, create char_map.json in pipeline_data/
echo  Format: {"永": "char_0001.png", "国": "char_0002.png", ...}
echo  You need ~150-300 labeled characters for good results.
echo ================================================================
pause
