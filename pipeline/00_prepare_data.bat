@echo off
chcp 65001 >nul
echo ============================================================
echo   书法风格迁移 - 训练数据准备
echo   源字体: SimSun (宋体) - 标准骨架
echo   目标字体: SimKai (楷体) - 书法风格
echo ============================================================
echo.

cd /d "%~dp0.."

set COUNT=300
set IMG_SIZE=128
set OUTPUT=pipeline_data\dataset

if "%~1" neq "" set COUNT=%~1
if "%~2" neq "" set IMG_SIZE=%~2

echo [配置]
echo   字符数: %COUNT%
echo   图像尺寸: %IMG_SIZE%x%IMG_SIZE%
echo   输出目录: %OUTPUT%
echo.

python pipeline\prepare_training_data.py ^
    --source-font "C:\Windows\Fonts\simsun.ttc" ^
    --target-font "C:\Windows\Fonts\simkai.ttf" ^
    --output %OUTPUT% ^
    --img-size %IMG_SIZE% ^
    --count %COUNT%

echo.
echo ============================================================
echo   数据准备完成! 按任意键退出...
echo ============================================================
pause >nul
