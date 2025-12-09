#!/usr/bin/env python3
"""
新聞抓取腳本
- 從 27 個 RSS 來源抓取新聞
- 簡體中文自動轉繁體（OpenCC）
- 非中文來源送 GPT-4o-mini 翻譯
"""

import os
import re
import json
import hashlib
import feedparser
import yaml
import opencc
from datetime import datetime, timezone, timedelta
from pathlib import Path
from openai import OpenAI
from bs4 import BeautifulSoup
import time

# === 設定 ===
SCRIPT_DIR = Path(__file__).parent
ROOT_DIR = SCRIPT_DIR.parent
POSTS_DIR = ROOT_DIR / "_posts"
DATA_DIR = ROOT_DIR / "_data"
CACHE_FILE = ROOT_DIR / ".fetched_urls.json"

# 時區
TW_TZ = timezone(timedelta(hours=8))

# OpenCC 轉換器（簡體到台灣繁體，含詞彙轉換）
converter = opencc.OpenCC('s2twp')

# OpenAI 客戶端
client = None
if os.getenv("OPENAI_API_KEY"):
    client = OpenAI()


def load_sources():
    """載入新聞來源設定"""
    sources_file = DATA_DIR / "sources.yml"
    with open(sources_file, 'r', encoding='utf-8') as f:
        return yaml.safe_load(f)


def load_fetched_urls():
    """載入已抓取的 URL 列表（避免重複）"""
    if CACHE_FILE.exists():
        with open(CACHE_FILE, 'r', encoding='utf-8') as f:
            data = json.load(f)
            # 只保留最近 7 天的記錄
            cutoff = (datetime.now() - timedelta(days=7)).isoformat()
            return {url: ts for url, ts in data.items() if ts > cutoff}
    return {}


def save_fetched_urls(urls):
    """儲存已抓取的 URL 列表"""
    with open(CACHE_FILE, 'w', encoding='utf-8') as f:
        json.dump(urls, f, ensure_ascii=False, indent=2)


def clean_html(html_content):
    """清理 HTML 標籤，保留純文字"""
    if not html_content:
        return ""
    soup = BeautifulSoup(html_content, 'html.parser')
    # 移除 script 和 style
    for tag in soup(['script', 'style']):
        tag.decompose()
    text = soup.get_text(separator='\n')
    # 清理多餘空白
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    return '\n\n'.join(lines)


def detect_language(text):
    """
    簡單偵測語言
    - 如果有大量中文字符，判斷是簡體還是繁體
    - 否則視為非中文
    """
    if not text:
        return 'unknown'

    # 計算中文字符數量
    chinese_chars = re.findall(r'[\u4e00-\u9fff]', text)
    if len(chinese_chars) < 10:
        return 'non-chinese'

    # 簡體特徵字
    simplified_chars = set('的是了我们你们这个那么没有什么为什么时候现在')
    # 繁體特徵字
    traditional_chars = set('的是了我們你們這個那麼沒有什麼為什麼時候現在')

    text_set = set(text)
    simplified_count = len(text_set & simplified_chars)
    traditional_count = len(text_set & traditional_chars)

    # 使用更精確的判斷
    simplified_only = set('们这么没为时现')  # 只在簡體中出現
    traditional_only = set('們這麼沒為時現')  # 只在繁體中出現

    has_simplified = bool(text_set & simplified_only)
    has_traditional = bool(text_set & traditional_only)

    if has_traditional and not has_simplified:
        return 'zh-TW'
    elif has_simplified:
        return 'zh-CN'
    else:
        # 預設為簡體（比較常見）
        return 'zh-CN'


def convert_to_traditional(text):
    """簡體轉繁體"""
    if not text:
        return text
    return converter.convert(text)


def translate_with_gpt(text, source_lang='auto'):
    """使用 GPT-4o-mini 翻譯成繁體中文"""
    if not client:
        print("  [警告] 未設定 OPENAI_API_KEY，跳過翻譯")
        return text

    if not text or len(text.strip()) < 10:
        return text

    try:
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {
                    "role": "system",
                    "content": "你是一個專業的新聞翻譯員。請將以下新聞內容翻譯成繁體中文（台灣用語）。保持新聞的專業性和準確性。只輸出翻譯結果，不要加入任何解釋。"
                },
                {
                    "role": "user",
                    "content": text
                }
            ],
            temperature=0.3,
            max_tokens=4000
        )
        return response.choices[0].message.content.strip()
    except Exception as e:
        print(f"  [錯誤] 翻譯失敗: {e}")
        return text


def process_content(title, content, source_lang):
    """
    處理內容：根據語言進行轉換或翻譯
    """
    detected = detect_language(content) if source_lang == 'auto' else source_lang

    if detected == 'zh-TW':
        # 已是繁體，不需處理
        return title, content
    elif detected == 'zh-CN':
        # 簡體轉繁體
        return convert_to_traditional(title), convert_to_traditional(content)
    else:
        # 非中文，需要翻譯
        translated_title = translate_with_gpt(title)
        translated_content = translate_with_gpt(content)
        return translated_title, translated_content


def generate_slug(title, url):
    """產生 URL-friendly 的 slug"""
    # 使用 URL 的 hash 確保唯一性
    url_hash = hashlib.md5(url.encode()).hexdigest()[:8]

    # 取標題前 30 個字符，移除特殊字符
    slug = re.sub(r'[^\w\u4e00-\u9fff]', '-', title[:30])
    slug = re.sub(r'-+', '-', slug).strip('-').lower()

    return f"{slug}-{url_hash}" if slug else url_hash


def save_post(source_id, source_name, entry, title, content, pub_date):
    """儲存文章為 Jekyll markdown"""
    # 產生檔名
    date_str = pub_date.strftime('%Y-%m-%d')
    slug = generate_slug(title, entry.link)
    filename = f"{date_str}-{source_id}-{slug}.md"
    filepath = POSTS_DIR / filename

    # 檢查是否已存在
    if filepath.exists():
        return False

    # 產生 front matter
    post_content = f"""---
layout: post
title: "{title.replace('"', '\\"')}"
date: {pub_date.strftime('%Y-%m-%d %H:%M:%S')} +0800
author: {source_name}
from: {entry.link}
tags: [ {source_id} ]
categories: [ {source_id} ]
---

{content}
"""

    # 確保目錄存在
    POSTS_DIR.mkdir(parents=True, exist_ok=True)

    # 寫入檔案
    with open(filepath, 'w', encoding='utf-8') as f:
        f.write(post_content)

    return True


def parse_date(entry):
    """解析文章發布日期"""
    # 嘗試多種日期欄位
    for date_field in ['published_parsed', 'updated_parsed', 'created_parsed']:
        if hasattr(entry, date_field) and getattr(entry, date_field):
            try:
                time_tuple = getattr(entry, date_field)
                dt = datetime(*time_tuple[:6])
                return dt.replace(tzinfo=TW_TZ)
            except:
                pass

    # 如果沒有日期，使用現在時間
    return datetime.now(TW_TZ)


def fetch_source(source, fetched_urls):
    """抓取單一來源的新聞"""
    source_id = source['id']
    source_name = source['name']
    rss_url = source['rss']
    source_lang = source.get('lang', 'auto')

    print(f"\n[{source_name}] 抓取中...")

    try:
        feed = feedparser.parse(rss_url)

        if feed.bozo and not feed.entries:
            print(f"  [錯誤] 無法解析 RSS: {feed.bozo_exception}")
            return 0

        new_count = 0
        for entry in feed.entries[:15]:  # 每次最多 15 篇
            url = entry.link

            # 檢查是否已抓取
            if url in fetched_urls:
                continue

            # 取得標題和內容
            title = entry.get('title', '無標題')

            # 嘗試取得完整內容
            content = ''
            if hasattr(entry, 'content') and entry.content:
                content = entry.content[0].get('value', '')
            elif hasattr(entry, 'summary'):
                content = entry.summary
            elif hasattr(entry, 'description'):
                content = entry.description

            # 清理 HTML
            content = clean_html(content)
            title = clean_html(title)

            if not title or len(title) < 2:
                continue

            # 處理語言
            print(f"  處理: {title[:40]}...")
            title, content = process_content(title, content, source_lang)

            # 取得發布日期
            pub_date = parse_date(entry)

            # 儲存文章
            if save_post(source_id, source_name, entry, title, content, pub_date):
                new_count += 1
                fetched_urls[url] = datetime.now().isoformat()
                print(f"  [新增] {title[:40]}")

        print(f"  完成，新增 {new_count} 篇")
        return new_count

    except Exception as e:
        print(f"  [錯誤] {e}")
        return 0


def main():
    """主程式"""
    print("=" * 60)
    print(f"新聞抓取開始 - {datetime.now(TW_TZ).strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 60)

    # 載入設定
    sources = load_sources()
    fetched_urls = load_fetched_urls()

    print(f"來源數量: {len(sources)}")
    print(f"已抓取 URL 數量: {len(fetched_urls)}")

    # 抓取各來源
    total_new = 0
    for source in sources:
        new_count = fetch_source(source, fetched_urls)
        total_new += new_count

        # 避免請求過快
        time.sleep(1)

    # 儲存已抓取的 URL
    save_fetched_urls(fetched_urls)

    print("\n" + "=" * 60)
    print(f"抓取完成！共新增 {total_new} 篇文章")
    print("=" * 60)


if __name__ == '__main__':
    main()
