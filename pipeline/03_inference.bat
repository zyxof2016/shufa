@echo off
REM ============================================================
REM Step 3: Batch Inference - Generate All Characters
REM ============================================================

echo.
echo ================================================================
echo  Step 3: Batch Inference - Generate All Characters
echo ================================================================
echo.

REM --- Configuration ---
set CHECKPOINT=pipeline_data\checkpoints\best.pth
set SOURCE_FONT=C:\Windows\Fonts\simsun.ttc
set OUTPUT_DIR=pipeline_data\generated
set BATCH_SIZE=16

python pipeline/inference.py ^
    --checkpoint "%CHECKPOINT%" ^
    --source-font "%SOURCE_FONT%" ^
    --output "%OUTPUT_DIR%" ^
    --batch-size %BATCH_SIZE% ^
    --full

echo.
echo ================================================================
echo  Done! Generated characters: %OUTPUT_DIR%\
echo  Manifest: %OUTPUT_DIR%\manifest.json
echo ================================================================
pause
