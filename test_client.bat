@echo off
echo Testing Cloud System API...
call cloud_env\Scripts\activate
python test_client.py
pause