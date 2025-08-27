#!/usr/bin/env python3
# ==============================================
# Обзор модуля
# ----------------------------------------------
# Скрипт:
# 1) скачивает сайт (wget),
# 2) модифицирует HTML (title, h1, текстовые узлы, alt),
# 3) выкладывает результат в директорию nginx и пишет конфиг на порт 8008.
# Повторный запуск заменяет старый сайт новым.
# ==============================================
import argparse
import os
import shutil
import subprocess
import sys
import tempfile
import random
from pathlib import Path

from bs4 import BeautifulSoup

# ==============================================
# Вспомогательные системные функции
# ----------------------------------------------
# ensure_binary_exists: проверка наличия внешней утилиты (wget)
# run_command: безопасный запуск внешних команд
# ==============================================


def ensure_binary_exists(binary_name: str) -> None:
    if shutil.which(binary_name) is None:
        print(f"Error: required binary '{binary_name}' not found in PATH.")
        sys.exit(1)


def run_command(command: list[str]) -> None:
    try:
        subprocess.run(command, check=True)
    except subprocess.CalledProcessError as exc:
        print(f"Command failed: {' '.join(command)}\nExit code: {exc.returncode}")
        sys.exit(exc.returncode)


def download_site(url: str, dest_dir: Path) -> Path:
    # Скачивание сайта целиком через wget с нужными флагами
    ensure_binary_exists("wget")
    dest_dir.mkdir(parents=True, exist_ok=True)

    # Use wget to mirror the site
    # --mirror: turn on options suitable for mirroring
    # --convert-links: make links suitable for local viewing
    # --adjust-extension: save files with proper extensions
    # --page-requisites: get all assets (css/js/images)
    # --no-parent: don't ascend to the parent directory
    # --no-host-directories: do not create host-prefixed dirs
    # -e robots=off: ignore robots.txt
    command = [
        "wget",
        # "--mirror",
        "--convert-links",
        "--adjust-extension",
        # "--page-requisites",
        "--no-parent",
        "--no-host-directories",
        # "--level=0",
        # "--max-redirect=0",
        # "--quota=10m",
        "--tries=3",
        "--timeout=15",
        "--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
        "-e",
        "robots=off",
        "--directory-prefix",
        str(dest_dir),
        url,
    ]

    run_command(command)
    return dest_dir


def inject_keyword_into_text(text: str, keyword: str) -> str:
    # Случайная вставка keyword внутрь текста
    if not text or not text.strip():
        return text
    # Choose a random insertion point not at extremes
    insert_pos = random.randint(1, max(1, len(text) - 1))
    sep = " " if not text[insert_pos - 1].isspace() else ""
    return text[:insert_pos] + f"{sep}{keyword} " + text[insert_pos:]


def modify_html_files(root: Path, keyword: str) -> None:
    # Поиск всех HTML и внесение правок: title, h1, текстовые узлы, alt
    html_exts = {".html", ".htm"}
    targets = []
    for path in root.rglob("*"):
        if path.suffix.lower() in html_exts and path.is_file():
            targets.append(path)

    random.shuffle(targets)

    for file_path in targets:
        try:
            with open(file_path, "rb") as f:
                content = f.read()
            soup = BeautifulSoup(content, "html.parser")

            # Ensure <head> and <body> exist — гарантируем корректную структуру
            if soup.html is None:
                continue
            if soup.head is None:
                soup.html.insert(0, soup.new_tag("head"))
            if soup.body is None:
                soup.html.append(soup.new_tag("body"))

            # Title modification — добавляем keyword к заголовку страницы
            title = soup.head.title
            if title and title.string:
                title.string.replace_with(f"{title.string.strip()} {keyword}")
            else:
                new_title = soup.new_tag("title")
                new_title.string = keyword
                soup.head.append(new_title)

            # добавляем/создаём h1 с keyword
            h1 = soup.body.find("h1")
            if h1:
                existing = h1.get_text(strip=False)
                h1.string = f"{existing.strip()} {keyword}" if existing else keyword
            else:
                new_h1 = soup.new_tag("h1")
                new_h1.string = keyword

                if soup.body.contents:
                    soup.body.insert(0, new_h1)
                else:
                    soup.body.append(new_h1)

            # вставка в текстовые теги
            candidate_tags = ["p", "span", "li", "a", "div"]
            found_tags = soup.find_all(candidate_tags)
            random.shuffle(found_tags)
            injections = 0
            max_injections = max(2, min(8, len(found_tags)))

            for tag in found_tags:
                if injections >= max_injections:
                    break

                if tag.string and tag.string.strip():
                    tag.string.replace_with(
                        inject_keyword_into_text(tag.string, keyword)
                    )
                    injections += 1
                else:
                    text_node = tag.find(string=True)
                    if text_node and text_node.strip():
                        text_node.replace_with(
                            inject_keyword_into_text(text_node, keyword)
                        )
                        injections += 1

            # корректируем alt у картинок
            for img in soup.find_all("img"):
                alt = img.get("alt")
                if alt:
                    img["alt"] = f"{alt} {keyword}"
                else:
                    img["alt"] = keyword

            with open(file_path, "wb") as f:
                f.write(soup.encode(formatter="html"))
        except Exception as exc:
            print(f"Warning: failed to process {file_path}: {exc}")


def clean_dir(path: Path) -> None:
    # Очистка целевой папки перед выкладкой
    if path.exists():
        for child in path.iterdir():
            if child.is_file() or child.is_symlink():
                child.unlink(missing_ok=True)  # type: ignore[arg-type]
            else:
                shutil.rmtree(child, ignore_errors=True)


def deploy_site(source_dir: Path, nginx_root: Path, nginx_conf_path: Path) -> None:
    # Копирование результата в nginx root и генерация конфига на 8008
    nginx_root.mkdir(parents=True, exist_ok=True)
    clean_dir(nginx_root)

    # Copy contents
    for item in source_dir.iterdir():
        target = nginx_root / item.name
        if item.is_dir():
            shutil.copytree(item, target, dirs_exist_ok=True)
        else:
            shutil.copy2(item, target)

    if not any((nginx_root / name).exists() for name in ("index.html", "index.htm")):
        candidates = list(nginx_root.rglob("*.html"))
        if candidates:
            (nginx_root / "index.html").write_text(
                candidates[0].read_text(encoding="utf-8", errors="ignore"),
                encoding="utf-8",
            )

    #  серверный блок nginx для готового сайта
    nginx_conf_path.parent.mkdir(parents=True, exist_ok=True)
    server_block = f"""
server {{
    listen 8008;
    server_name _;
    root {nginx_root};
    index index.html index.htm;
    location / {{
        try_files $uri $uri/ =404;
    }}
    access_log /var/log/nginx/scraped_access.log;
    error_log /var/log/nginx/scraped_error.log;
}}
"""
    nginx_conf_path.write_text(server_block, encoding="utf-8")

    # Try to reload nginx if available — мягкая перезагрузка, если доступен
    if shutil.which("nginx"):
        try:
            subprocess.run(["nginx", "-s", "reload"], check=True)
        except subprocess.CalledProcessError:
            # Fallback: try to start if not running
            try:
                subprocess.run(["nginx"], check=True)
            except Exception:
                pass


def parse_args() -> argparse.Namespace:
    # Аргументы CLI: откуда качать, что вставлять, и куда выкладывать
    parser = argparse.ArgumentParser(
        description="Mirror a site, inject keyword, and serve via nginx on 8008"
    )
    parser.add_argument("--url", required=True, help="Source site URL to mirror")
    parser.add_argument(
        "--keyword", required=True, help="Keyword to inject into content"
    )
    parser.add_argument(
        "--work-dir",
        default=str(Path(__file__).resolve().parent / "_work"),
        help="Working directory for downloads",
    )
    parser.add_argument(
        "--nginx-root",
        default="/var/www/scraped",
        help="Nginx root directory for deployed site",
    )
    parser.add_argument(
        "--nginx-conf",
        default="/etc/nginx/http.d/scraped.conf",
        help="Path to nginx site config to write",
    )
    return parser.parse_args()


def main() -> None:
    # Основной сценарий: скачать -> модифицировать -> выложить -> (перезапустить nginx)
    args = parse_args()
    work_dir = Path(args.work_dir)
    nginx_root = Path(args.nginx_root)
    nginx_conf = Path(args.nginx_conf)

    # Fresh temp dir inside work_dir for download
    work_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=str(work_dir)) as tmp:
        dl_dir = Path(tmp) / "site"
        dl_dir.mkdir(parents=True, exist_ok=True)

        print(f"Downloading site from {args.url} ...")
        download_site(args.url, dl_dir)

        # If wget created nested directory due to URL path, flatten to the first directory containing index.html if needed
        # Determine the directory with the most html files
        candidate = dl_dir
        subdirs = [p for p in dl_dir.iterdir() if p.is_dir()]
        if len(subdirs) == 1 and not any(
            p.suffix in (".html", ".htm") for p in dl_dir.iterdir() if p.is_file()
        ):
            candidate = subdirs[0]

        print("Modifying HTML files with keyword ...")
        modify_html_files(candidate, args.keyword)

        print("Deploying site to nginx root ...")
        deploy_site(candidate, nginx_root, nginx_conf)

    print(
        "Done. If nginx is running, the site should be available on http://localhost:8008"
    )


if __name__ == "__main__":
    main()
