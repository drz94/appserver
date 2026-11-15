@echo off
cd /d D:\Proj\my_env\appserver
python manage.py shell -c "from production.models import DeviceInstance, ComponentInstance; print('Device count:', DeviceInstance.objects.count()); print('Component count:', ComponentInstance.objects.count())"
