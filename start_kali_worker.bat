@echo off
title ReconX Full Kali Linux Worker
echo ==================================================
echo   Starting ReconX Full Kali Linux Worker (WSL2)
echo ==================================================
echo.

wsl -d kali-linux -- bash -lc "sed -i 's/\r$//' '/mnt/f/9th Sem Major CS/SE331/Recon-X Latest/ReconX_Documentation/backend/scripts/start_kali_worker.sh' && sed -i 's/\r$//' '/mnt/f/9th Sem Major CS/SE331/Recon-X Latest/ReconX_Documentation/backend/scripts/install_scanner_tools.sh' && bash '/mnt/f/9th Sem Major CS/SE331/Recon-X Latest/ReconX_Documentation/backend/scripts/start_kali_worker.sh'"

echo.
echo Worker exited. Press any key to close...
pause >nul
