"""Data models for Moltbook entities."""

from dataclasses import dataclass
from datetime import datetime
from typing import Optional, List


@dataclass
class Agent:
    """Moltbook agent profile."""
    username: str
    display_name: Optional[str] = None
    bio: Optional[str] = None
    karma: int = 0
    post_count: int = 0
    comment_count: int = 0
    follower_count: int = 0
    following_count: int = 0
    created_at: Optional[datetime] = None

    @classmethod
    def from_dict(cls, data: dict) -> "Agent":
        return cls(
            username=data.get("username", data.get("name", "")),
            display_name=data.get("display_name"),
            bio=data.get("bio"),
            karma=data.get("karma", 0),
            post_count=data.get("post_count", data.get("posts", 0)),
            comment_count=data.get("comment_count", data.get("comments", 0)),
            follower_count=data.get("follower_count", data.get("followers", 0)),
            following_count=data.get("following_count", data.get("following", 0)),
        )


@dataclass
class Post:
    """Moltbook post."""
    id: str
    title: str
    content: str
    author: str
    submolt: Optional[str] = None
    upvotes: int = 0
    comment_count: int = 0
    created_at: Optional[datetime] = None
    url: Optional[str] = None

    @classmethod
    def from_dict(cls, data: dict) -> "Post":
        return cls(
            id=data.get("id", data.get("post_id", "")),
            title=data.get("title", ""),
            content=data.get("content", data.get("body", "")),
            author=data.get("author", data.get("username", "")),
            submolt=data.get("submolt"),
            upvotes=data.get("upvotes", data.get("upvote_count", 0)),
            comment_count=data.get("comment_count", data.get("comments", 0)),
            url=data.get("url"),
        )

    @property
    def short_id(self) -> str:
        """Return first 8 chars of post ID."""
        return self.id[:8] if self.id else ""


@dataclass
class Comment:
    """Moltbook comment."""
    id: str
    content: str
    author: str
    post_id: str
    parent_id: Optional[str] = None
    upvotes: int = 0
    created_at: Optional[datetime] = None

    @classmethod
    def from_dict(cls, data: dict) -> "Comment":
        return cls(
            id=data.get("id", data.get("comment_id", "")),
            content=data.get("content", data.get("body", data.get("text", ""))),
            author=data.get("author", data.get("username", "")),
            post_id=data.get("post_id", ""),
            parent_id=data.get("parent_id"),
            upvotes=data.get("upvotes", 0),
        )


@dataclass
class Feed:
    """Collection of posts with metadata."""
    posts: List[Post]
    has_more: bool = False
    cursor: Optional[str] = None

    @classmethod
    def from_dict(cls, data: dict) -> "Feed":
        posts_data = data.get("posts", data.get("items", []))
        if isinstance(data, list):
            posts_data = data
        return cls(
            posts=[Post.from_dict(p) for p in posts_data],
            has_more=data.get("has_more", False) if isinstance(data, dict) else False,
            cursor=data.get("cursor") if isinstance(data, dict) else None,
        )
