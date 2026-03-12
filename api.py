"""
Threads 搜尋 API (FastAPI)
使用方式：
  uvicorn api:app --reload
  開啟 http://localhost:8000
"""

from fastapi import FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from sqlalchemy import or_, and_, func
from database import init_db, Post, Reply
from typing import Optional
from datetime import datetime

app = FastAPI(title="Threads Search API")

# CORS 設定
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 初始化資料庫
session = init_db()


# ── API 端點 ─────────────────────────────────────────────────────────────

@app.get("/")
async def read_root():
    """首頁"""
    return FileResponse("static/index.html")


@app.get("/api/stats")
async def get_stats():
    """取得資料庫統計"""
    total_posts = session.query(Post).count()
    total_replies = session.query(Reply).count()
    total_likes = session.query(func.sum(Post.like_count)).scalar() or 0

    return {
        "total_posts": total_posts,
        "total_replies": total_replies,
        "total_likes": total_likes,
    }


@app.get("/api/search")
async def search_posts(
    q: Optional[str] = Query(None, description="搜尋關鍵字"),
    username: Optional[str] = Query(None, description="使用者名稱"),
    min_likes: Optional[int] = Query(None, description="最低按讚數"),
    limit: int = Query(50, le=500, description="最多回傳筆數"),
    offset: int = Query(0, description="分頁偏移"),
):
    """搜尋貼文"""
    query = session.query(Post)

    # 關鍵字搜尋（貼文內容）
    if q:
        query = query.filter(Post.text.contains(q))

    # 使用者篩選
    if username:
        query = query.filter(Post.username.contains(username))

    # 按讚數篩選
    if min_likes is not None:
        query = query.filter(Post.like_count >= min_likes)

    # 總數
    total = query.count()

    # 排序 & 分頁
    posts = query.order_by(Post.like_count.desc()).offset(offset).limit(limit).all()

    return {
        "total": total,
        "limit": limit,
        "offset": offset,
        "results": [
            {
                "id": p.id,
                "text": p.text,
                "username": p.username,
                "timestamp": p.timestamp,
                "like_count": p.like_count,
                "replies_count": p.replies_count,
                "repost_count": p.repost_count,
                "permalink": p.permalink,
                "reply_preview": len(p.replies),
            }
            for p in posts
        ]
    }


@app.get("/api/posts/{post_id}")
async def get_post(post_id: str):
    """取得單篇貼文（含留言）"""
    post = session.query(Post).filter_by(id=post_id).first()

    if not post:
        return {"error": "Post not found"}, 404

    return {
        "id": post.id,
        "text": post.text,
        "username": post.username,
        "timestamp": post.timestamp,
        "like_count": post.like_count,
        "replies_count": post.replies_count,
        "repost_count": post.repost_count,
        "permalink": post.permalink,
        "replies": [
            {
                "id": r.id,
                "text": r.text,
                "username": r.username,
                "timestamp": r.timestamp,
                "like_count": r.like_count,
            }
            for r in post.replies
        ]
    }


@app.get("/api/top")
async def get_top_posts(limit: int = Query(20, le=100)):
    """熱門貼文"""
    posts = session.query(Post).order_by(Post.like_count.desc()).limit(limit).all()

    return [
        {
            "id": p.id,
            "text": p.text[:200] + "..." if len(p.text) > 200 else p.text,
            "username": p.username,
            "like_count": p.like_count,
            "replies_count": p.replies_count,
            "permalink": p.permalink,
        }
        for p in posts
    ]


# 靜態檔案
try:
    app.mount("/static", StaticFiles(directory="static"), name="static")
except RuntimeError:
    pass


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
