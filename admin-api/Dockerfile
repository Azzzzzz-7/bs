FROM python:3.9-slim

WORKDIR /app

# 安装系统依赖（验证码字体库等）
RUN apt-get update && apt-get install -y \
    libfreetype6-dev \
    libjpeg62-turbo-dev \
    libpng-dev \
    zlib1g-dev \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN python -c "p='requirements.txt';b=open(p,'rb').read();enc='utf-16' if b'\\x00' in b[:200] else 'utf-8-sig';open('requirements.utf8.txt','w',encoding='utf-8').write(b.decode(enc))"
RUN pip install --no-cache-dir --default-timeout=300 --retries=10 -r requirements.utf8.txt -i https://pypi.tuna.tsinghua.edu.cn/simple
RUN pip install gunicorn gevent

COPY . .

RUN chmod +x /app/entrypoint.sh
ENTRYPOINT ["/bin/sh", "/app/entrypoint.sh"]