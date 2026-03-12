"""
Threads 資料庫管理（SQLAlchemy ORM）
使用方式：
  python database.py import output/threads_AI_20240101_120000.json
  python database.py import-all output/

  # 使用遠端資料庫（設定 .env）
  DATABASE_URL=postgresql://user:pass@host:5432/dbname python database.py import-all output/
"""

import os
import json
import argparse
from datetime import datetime
from sqlalchemy import create_engine, Column, String, Integer, BigInteger, ForeignKey, Text
from sqlalchemy.orm import declarative_base, relationship, sessionmaker

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

Base = declarative_base()


# ── 資料表定義 ────────────────────────────────────────────────────────────

class Post(Base):
    __tablename__ = 'posts'

    id = Column(String, primary_key=True)  # Threads post ID
    text = Column(Text)
    timestamp = Column(BigInteger)
    username = Column(String, index=True)
    like_count = Column(Integer, default=0)
    replies_count = Column(Integer, default=0)
    repost_count = Column(Integer, default=0)
    permalink = Column(String)

    # 關聯
    replies = relationship("Reply", back_populates="post", cascade="all, delete-orphan")

    def __repr__(self):
        return f"<Post {self.id} @{self.username}>"


class Reply(Base):
    __tablename__ = 'replies'

    id = Column(String, primary_key=True)  # Reply ID
    post_id = Column(String, ForeignKey('posts.id'), index=True)
    text = Column(Text)
    timestamp = Column(BigInteger)
    username = Column(String, index=True)
    like_count = Column(Integer, default=0)

    # 關聯
    post = relationship("Post", back_populates="replies")

    def __repr__(self):
        return f"<Reply {self.id} @{self.username}>"


# ── 資料庫初始化 ──────────────────────────────────────────────────────────

def get_database_url(db_path=None):
    """取得資料庫連線字串（優先使用環境變數）"""
    # 優先使用環境變數
    url = os.getenv("DATABASE_URL")
    if url:
        return url

    # 否則使用本地 SQLite
    if not db_path:
        db_path = "threads.db"
    return f'sqlite:///{db_path}'


def init_db(db_path=None):
    """初始化資料庫"""
    url = get_database_url(db_path)

    # 顯示連線資訊（隱藏密碼）
    display_url = url
    if '@' in url and '://' in url:
        protocol = url.split('://')[0]
        rest = url.split('://', 1)[1]
        if '@' in rest:
            user_part, host_part = rest.split('@', 1)
            user = user_part.split(':')[0]
            display_url = f"{protocol}://{user}:***@{host_part}"

    print(f"連線資料庫：{display_url}")

    engine = create_engine(url)
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    return Session()


# ── 匯入 JSON ────────────────────────────────────────────────────────────

def import_json(session, json_path):
    """從 JSON 檔匯入貼文和留言"""
    with open(json_path, 'r', encoding='utf-8') as f:
        posts_data = json.load(f)

    imported_posts = 0
    imported_replies = 0
    skipped_posts = 0

    for p in posts_data:
        # 檢查是否已存在
        existing = session.query(Post).filter_by(id=p['id']).first()
        if existing:
            skipped_posts += 1
            continue

        # 建立貼文
        post = Post(
            id=p['id'],
            text=p.get('text', ''),
            timestamp=p.get('timestamp', 0),
            username=p.get('username', ''),
            like_count=p.get('like_count', 0),
            replies_count=p.get('replies_count', 0),
            repost_count=p.get('repost_count', 0),
            permalink=p.get('permalink', ''),
        )
        session.add(post)
        imported_posts += 1

        # 建立留言
        for r in p.get('replies', []):
            reply = Reply(
                id=r['id'],
                post_id=p['id'],
                text=r.get('text', ''),
                timestamp=r.get('timestamp', 0),
                username=r.get('username', ''),
                like_count=r.get('like_count', 0),
            )
            session.add(reply)
            imported_replies += 1

    session.commit()

    return {
        'imported_posts': imported_posts,
        'imported_replies': imported_replies,
        'skipped_posts': skipped_posts,
    }


def import_all_json(session, directory):
    """匯入目錄下所有 JSON 檔"""
    total_posts = 0
    total_replies = 0
    total_skipped = 0

    for filename in sorted(os.listdir(directory)):
        if not filename.endswith('.json'):
            continue

        filepath = os.path.join(directory, filename)
        print(f"\n匯入：{filename}")

        result = import_json(session, filepath)
        total_posts += result['imported_posts']
        total_replies += result['imported_replies']
        total_skipped += result['skipped_posts']

        print(f"  貼文：+{result['imported_posts']} 筆（略過 {result['skipped_posts']} 筆）")
        print(f"  留言：+{result['imported_replies']} 筆")

    print(f"\n{'='*50}")
    print(f"總計匯入：{total_posts} 篇貼文、{total_replies} 則留言")
    print(f"略過重複：{total_skipped} 篇")
    print(f"{'='*50}")


# ── 查詢範例 ─────────────────────────────────────────────────────────────

def show_stats(session):
    """顯示資料庫統計"""
    total_posts = session.query(Post).count()
    total_replies = session.query(Reply).count()

    print(f"\n資料庫統計")
    print(f"{'='*50}")
    print(f"貼文總數：{total_posts}")
    print(f"留言總數：{total_replies}")
    print(f"{'='*50}")


def show_top_posts(session, limit=10):
    """顯示熱門貼文"""
    posts = session.query(Post).order_by(Post.like_count.desc()).limit(limit).all()

    print(f"\n熱門貼文 Top {limit}")
    print(f"{'='*50}")
    for i, p in enumerate(posts, 1):
        snippet = (p.text or '').strip().replace('\n', ' ')[:60]
        print(f"{i}. @{p.username} | ❤ {p.like_count}")
        print(f"   {snippet}...")
    print(f"{'='*50}")


# ── 主程式 ───────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="Threads 資料庫管理")
    parser.add_argument('command', choices=['import', 'import-all', 'stats', 'top'],
                        help='指令：import（匯入單一檔案）、import-all（匯入目錄）、stats（統計）、top（熱門）')
    parser.add_argument('path', nargs='?', help='JSON 檔案或目錄路徑')
    parser.add_argument('--db', default=None, help='SQLite 資料庫檔案路徑（預設 threads.db，若設定 DATABASE_URL 則忽略）')
    args = parser.parse_args()

    session = init_db(args.db)

    if args.command == 'import':
        if not args.path:
            print("請指定 JSON 檔案路徑")
            return
        result = import_json(session, args.path)
        print(f"匯入完成：{result['imported_posts']} 篇貼文、{result['imported_replies']} 則留言")
        print(f"略過重複：{result['skipped_posts']} 篇")

    elif args.command == 'import-all':
        if not args.path:
            print("請指定目錄路徑")
            return
        import_all_json(session, args.path)

    elif args.command == 'stats':
        show_stats(session)

    elif args.command == 'top':
        show_top_posts(session)


if __name__ == '__main__':
    main()
