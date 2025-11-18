@echo off
echo Installing Cloud Computing Simulation Dependencies...
python -m venv cloud_env
call cloud_env\Scripts\activate
echo Upgrading pip...
python -m pip install --upgrade pip
echo Installing packages...
pip install -r requirements.txt
echo Installation Complete!
pause
