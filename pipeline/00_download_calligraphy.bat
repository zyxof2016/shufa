@echo off
chcp 65001 >nul
echo ============================================================
echo   书法风格迁移 - 真实碑帖数据下载与准备
echo.
echo   数据源（三种方式任选）:
echo     1. 书法字典网站爬取 (无需下载, 逐字获取, 按书法家分目录)
echo     2. Google Drive 完整数据集 (747MB, 7328字)
echo     3. 百度 AI Studio / 天池 (国内更快)
echo ============================================================
echo.

cd /d "%~dp0.."

set COUNT=200
set IMG_SIZE=128
set OUTPUT=pipeline_data\dataset
set CALLIGRAPHER=

if "%~1" neq "" set COUNT=%~1
if "%~2" neq "" set CALLIGRAPHER=%~2

echo [配置]
echo   字符数: %COUNT%
if "%CALLIGRAPHER%" neq "" (
    echo   书法家: %CALLIGRAPHER%
) else (
    echo   书法家: 全部
)
echo   图像尺寸: %IMG_SIZE%x%IMG_SIZE%
echo   输出目录: %OUTPUT%
echo.

if "%CALLIGRAPHER%" neq "" (
    echo [爬取模式] 从书法字典网站爬取 %CALLIGRAPHER% 的 %COUNT% 个字
    echo [注意] 爬取速度约 2-3 秒/字, 请耐心等待...
    echo.
    python pipeline\download_calligraphy.py ^
        --scrape %COUNT% ^
        --scrape-style kaiti ^
        --calligrapher %CALLIGRAPHER% ^
        --source-font "C:\Windows\Fonts\simsun.ttc" ^
        --output %OUTPUT% ^
        --img-size %IMG_SIZE%
) else (
    echo [爬取模式] 从书法字典网站爬取 %COUNT% 个字（所有书法家）
    echo [注意] 爬取速度约 2-3 秒/字, 请耐心等待...
    echo.
    python pipeline\download_calligraphy.py ^
        --scrape %COUNT% ^
        --scrape-style kaiti ^
        --source-font "C:\Windows\Fonts\simsun.ttc" ^
        --output %OUTPUT% ^
        --img-size %IMG_SIZE%
)

echo.
echo ============================================================
echo   常见书法家:
echo     欧阳询 (欧体)    柳公权 (柳体)    颜真卿 (颜体)
echo     赵孟頫 (赵体)    王羲之          米芾
echo.
echo   示例:
echo     00_download_calligraphy.bat 200 欧阳询
echo     00_download_calligraphy.bat 200 柳公权
echo ============================================================
pause >nul
