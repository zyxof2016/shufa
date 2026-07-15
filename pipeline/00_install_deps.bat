@echo off
REM ============================================================
REM Step 0: Install Dependencies
REM ============================================================

echo.
echo ================================================================
echo  Step 0: Install Dependencies
echo ================================================================
echo.

REM Create conda environment (optional, recommended)
echo [1/4] Installing PyTorch (CUDA 12.x)...
pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu121

echo [2/4] Installing image processing libraries...
pip install Pillow opencv-python numpy scipy tqdm

echo [3/4] Installing font tools...
pip install fonttools

echo [4/4] Checking installation...
python -c "import torch; print(f'PyTorch: {torch.__version__}'); print(f'CUDA: {torch.cuda.is_available()}')"

echo.
echo ================================================================
echo  Done! If CUDA is available, proceed to Step 1.
echo ================================================================
pause
