#!/bin/sh

# 1. 尝试创建数据库
# 这里的逻辑是：容器启动时，先尝试连库建表。
# 如果数据库还没准备好（Docker启动有时有延迟），让它报错也没事，
# Docker 的 restart: always 策略会自动重启这个容器再次尝试，直到成功。
echo "正在初始化数据库..."
python createDatabase.py

# 2. 数据库迁移
echo "正在执行数据库迁移..."
python manage.py makemigrations
python manage.py migrate

# 3. 初始化基础数据
echo "正在写入初始数据..."
python initDatabase.py

# 4. 启动 Gunicorn 服务
echo "正在启动后端服务..."
# exec 命令能让 gunicorn 接收到系统信号（方便停止容器）
exec gunicorn application.wsgi -c gunicorn.conf.py