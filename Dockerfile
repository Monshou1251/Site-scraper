FROM alpine:latest

# Установка необходимых пакетов
RUN apk add --no-cache \
    nginx \
    wget \
    python3 \
    py3-beautifulsoup4 \
    bash

# Создание директорий
RUN mkdir -p /scrapper /var/www/scraped /etc/nginx/http.d

# Копирование файлов
COPY scrapper/scraper.py /scrapper/

# Создание исполняемого скрипта
RUN echo '#!/bin/sh' > /scrapper/scraper && \
    echo 'cd /scrapper' >> /scrapper/scraper && \
    echo 'python3 scraper.py "$@"' >> /scrapper/scraper && \
    chmod +x /scrapper/scraper

# Базовый конфиг nginx
RUN echo 'events { worker_connections 1024; }' > /etc/nginx/nginx.conf && \
    echo 'http { include /etc/nginx/http.d/*.conf; }' >> /etc/nginx/nginx.conf

# Открытие порта
EXPOSE 8008

# Запуск nginx в фоне и bash
CMD ["sh", "-c", "nginx && exec sh"]
