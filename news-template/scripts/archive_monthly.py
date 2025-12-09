#!/usr/bin/env python3
"""
月份存檔腳本
- 將指定月份的文章移動到存檔目錄
- 產生存檔 repo 所需的結構
"""

import os
import sys
import shutil
from pathlib import Path
from datetime import datetime, timedelta

SCRIPT_DIR = Path(__file__).parent
ROOT_DIR = SCRIPT_DIR.parent
POSTS_DIR = ROOT_DIR / "_posts"
ARCHIVE_DIR = ROOT_DIR / "archives"


def get_target_month():
    """取得要存檔的月份"""
    if len(sys.argv) > 1:
        return sys.argv[1]  # 格式: YYMM
    else:
        # 預設為上個月
        last_month = datetime.now().replace(day=1) - timedelta(days=1)
        return last_month.strftime('%y%m')


def archive_month(month_str):
    """
    存檔指定月份的文章

    Args:
        month_str: 月份字串，格式為 YYMM（例如 2512）
    """
    # 解析月份
    year = int('20' + month_str[:2])
    month = int(month_str[2:])
    year_month_prefix = f"{year}-{month:02d}"

    print(f"存檔月份: {year_month_prefix}")

    # 建立存檔目錄
    archive_path = ARCHIVE_DIR / month_str / "_posts"
    archive_path.mkdir(parents=True, exist_ok=True)

    # 複製設定檔
    config_src = ROOT_DIR / "_config.yml"
    config_dst = ARCHIVE_DIR / month_str / "_config.yml"

    if config_src.exists():
        # 讀取並修改 baseurl
        with open(config_src, 'r', encoding='utf-8') as f:
            config_content = f.read()

        # 修改 baseurl
        import re
        config_content = re.sub(
            r'baseurl:\s*"[^"]*"',
            f'baseurl: "/{month_str}"',
            config_content
        )

        with open(config_dst, 'w', encoding='utf-8') as f:
            f.write(config_content)

    # 複製 layouts 和 includes
    for subdir in ['_layouts', '_includes', '_data', 'assets']:
        src = ROOT_DIR / subdir
        dst = ARCHIVE_DIR / month_str / subdir
        if src.exists() and not dst.exists():
            shutil.copytree(src, dst)

    # 複製 index.html
    index_src = ROOT_DIR / "index.html"
    index_dst = ARCHIVE_DIR / month_str / "index.html"
    if index_src.exists():
        shutil.copy2(index_src, index_dst)

    # 複製 Gemfile
    gemfile_src = ROOT_DIR / "Gemfile"
    gemfile_dst = ARCHIVE_DIR / month_str / "Gemfile"
    if gemfile_src.exists():
        shutil.copy2(gemfile_src, gemfile_dst)

    # 移動該月份的文章
    moved_count = 0
    if POSTS_DIR.exists():
        for post_file in POSTS_DIR.glob(f"{year_month_prefix}-*.md"):
            dst_file = archive_path / post_file.name
            shutil.move(str(post_file), str(dst_file))
            moved_count += 1
            print(f"  移動: {post_file.name}")

    print(f"\n完成！共移動 {moved_count} 篇文章到 archives/{month_str}/")

    # 提示用戶
    print(f"""
後續步驟：
1. 將 archives/{month_str}/ 目錄推送到新的 repo: {month_str}
2. 或者直接在這個 repo 中使用 GitHub Pages 的子目錄功能

建立新 repo 的指令：
  cd archives/{month_str}
  git init
  git add -A
  git commit -m "Archive {year_month_prefix}"
  git branch -M main
  git remote add origin https://github.com/yunjintw/{month_str}.git
  git push -u origin main
""")


def cleanup_old_posts(keep_days=7):
    """
    清理超過指定天數的文章（可選）
    """
    if not POSTS_DIR.exists():
        return

    cutoff = datetime.now() - timedelta(days=keep_days)
    cutoff_str = cutoff.strftime('%Y-%m-%d')

    for post_file in POSTS_DIR.glob("*.md"):
        # 解析檔名日期
        date_part = post_file.name[:10]
        if date_part < cutoff_str:
            print(f"  刪除舊文章: {post_file.name}")
            post_file.unlink()


def main():
    month_str = get_target_month()
    print(f"=" * 60)
    print(f"月份存檔腳本")
    print(f"=" * 60)

    archive_month(month_str)


if __name__ == '__main__':
    main()
