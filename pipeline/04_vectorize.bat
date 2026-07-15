@echo off
REM ============================================================
REM Step 4: Vectorize - Bitmap to SVG
REM ============================================================

echo.
echo ================================================================
echo  Step 4: Vectorize - Bitmap to SVG
echo ================================================================
echo.

REM --- Configuration ---
set INPUT_DIR=pipeline_data\generated
set OUTPUT_DIR=pipeline_data\svg
set TURDSIZE=3
set ALPHAMAX=1.0

python pipeline/vectorize.py ^
    --input "%INPUT_DIR%" ^
    --output "%OUTPUT_DIR%" ^
    --manifest "%INPUT_DIR%\manifest.json" ^
    --turdsize %TURDSIZE% ^
    --alphamax %ALPHAMAX%

echo.
echo ================================================================
echo  Done! SVG glyphs: %OUTPUT_DIR%\
echo  Manifest: %OUTPUT_DIR%\vector_manifest.json
echo ================================================================
pause
