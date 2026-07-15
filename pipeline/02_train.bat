@echo off
REM ============================================================
REM Step 2: Train Font GAN Model
REM ============================================================
REM TensorBoard: Open a NEW terminal and run:
REM   tensorboard --logdir pipeline_data\checkpoints\tensorboard --port 6006
REM   Then open http://localhost:6006 in your browser
REM ============================================================

echo.
echo ================================================================
echo  Step 2: Train Font GAN Model
echo ================================================================
echo.
echo  TIP: Open another terminal and run TensorBoard:
echo    tensorboard --logdir pipeline_data\checkpoints\tensorboard --port 6006
echo    Then open http://localhost:6006
echo.

REM --- Configuration ---
set DATA_DIR=pipeline_data\dataset
set OUTPUT_DIR=pipeline_data\checkpoints
set EPOCHS=100
set BATCH_SIZE=4
set LEARNING_RATE=0.0002
set IMG_SIZE=128
set BASE_CHANNELS=32

echo Settings:
echo   Data: %DATA_DIR%
echo   Epochs: %EPOCHS%
echo   Batch Size: %BATCH_SIZE%
echo   Learning Rate: %LEARNING_RATE%
echo   Image Size: %IMG_SIZE%
echo   TensorBoard: ENABLED (default)
echo.

python pipeline/train.py ^
    --data-dir "%DATA_DIR%" ^
    --output "%OUTPUT_DIR%" ^
    --epochs %EPOCHS% ^
    --batch-size %BATCH_SIZE% ^
    --lr %LEARNING_RATE% ^
    --img-size %IMG_SIZE% ^
    --base-channels %BASE_CHANNELS% ^
    --log-interval 5 ^
    --save-interval 10 ^
    --sample-interval 5 ^
    --tensorboard

echo.
echo ================================================================
echo  Done! Best model: %OUTPUT_DIR%\best.pth
echo  Check samples in: %OUTPUT_DIR%\samples\
echo  TensorBoard logs: %OUTPUT_DIR%\tensorboard\
echo ================================================================
pause
