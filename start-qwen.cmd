@echo off
setlocal
cd /d "%~dp0"
if not defined DASHSCOPE_API_KEY (
  echo DASHSCOPE_API_KEY is missing. Set it in your environment or use start.cmd for local mode.
  pause
  exit /b 1
)
set "BANXUE_QWEN=1"
set "BANXUE_PORT=8628"
echo Qwen mode. Supported questions and retrieved excerpts will be sent to DashScope.
echo API charges may apply. Press Ctrl+C to stop.
call "%~dp0start.cmd"
exit /b %errorlevel%
