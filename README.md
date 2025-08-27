# Site Scraper

Docker-образ для скачивания сайтов с модификацией HTML и раздачи через nginx.

## Сборка и запуск

### 1. Клонировать репозиторий

```bash
git clone https://github.com/monshou1251/Site-scraper.git
cd site-scraper
```

### 2. Собрать образ

```bash
docker build -t site-scraper .
```

### 3. Запустить контейнер

```bash
docker run -it -p 8008:8008 site-scraper
```

### 3. Использование

Внутри контейнера:

```bash
cd /scrapper
./scraper --url https://example.com --keyword PinUp
```

Сайт будет доступен на http://localhost:8008

## Что делает скрипт

1. Скачивает указанный сайт
2. Модифицирует HTML (добавляет keyword в title, h1, текстовые теги)
3. Разворачивает результат через nginx на порту 8008

## Локальное тестирование (без Docker)

```bash
# Установить зависимости
pip install beautifulsoup4

# Запустить скрипт
python scrapper\scraper.py --url https://example.com --keyword PinUp --work-dir .\_work --nginx-root .\_out\site --nginx-conf .\_out\nginx\scraped.conf

# Раздать результат локально
python -m http.server 8008 -d .\_out\site
```
