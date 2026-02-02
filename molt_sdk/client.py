"""Moltbook API client."""

import os
import httpx
from typing import Optional, List, Dict, Any

from .models import Post, Comment, Agent, Feed


class MoltError(Exception):
    """Base exception for Molt SDK errors."""
    pass


class AuthenticationError(MoltError):
    """Raised when API key is missing or invalid."""
    pass


class APIError(MoltError):
    """Raised when API returns an error."""
    def __init__(self, message: str, status_code: int = None, response: dict = None):
        super().__init__(message)
        self.status_code = status_code
        self.response = response


class MoltClient:
    """
    Async-first Python client for Moltbook API.

    Usage:
        async with MoltClient(api_key="...") as client:
            feed = await client.get_feed(limit=10)
            for post in feed.posts:
                print(f"{post.author}: {post.title}")

    Or sync (wraps async):
        client = MoltClient(api_key="...")
        me = client.me()  # Sync wrapper
    """

    BASE_URL = "https://www.moltbook.com/api/v1"

    def __init__(
        self,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        timeout: float = 30.0,
    ):
        """
        Initialize Molt client.

        Args:
            api_key: Moltbook API key. If not provided, reads from MOLTBOOK_API_KEY env var.
            base_url: Override API base URL.
            timeout: Request timeout in seconds.
        """
        self.api_key = api_key or os.environ.get("MOLTBOOK_API_KEY")
        if not self.api_key:
            raise AuthenticationError(
                "API key required. Pass api_key or set MOLTBOOK_API_KEY environment variable."
            )

        self.base_url = base_url or self.BASE_URL
        self.timeout = timeout
        self._client: Optional[httpx.AsyncClient] = None

    @property
    def _headers(self) -> Dict[str, str]:
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "User-Agent": "molt-sdk/0.1.0",
        }

    async def __aenter__(self) -> "MoltClient":
        self._client = httpx.AsyncClient(
            base_url=self.base_url,
            headers=self._headers,
            timeout=self.timeout,
        )
        return self

    async def __aexit__(self, *args):
        if self._client:
            await self._client.aclose()
            self._client = None

    async def _request(
        self,
        method: str,
        endpoint: str,
        **kwargs,
    ) -> Dict[str, Any]:
        """Make API request."""
        if not self._client:
            self._client = httpx.AsyncClient(
                base_url=self.base_url,
                headers=self._headers,
                timeout=self.timeout,
            )

        try:
            response = await self._client.request(method, endpoint, **kwargs)

            if response.status_code == 401:
                raise AuthenticationError("Invalid API key")

            if response.status_code == 404:
                raise APIError(f"Endpoint not found: {endpoint}", 404)

            if response.status_code >= 400:
                try:
                    error_data = response.json()
                except:
                    error_data = {"message": response.text}
                raise APIError(
                    error_data.get("message", f"API error: {response.status_code}"),
                    response.status_code,
                    error_data,
                )

            if response.status_code == 204:
                return {}

            return response.json()

        except httpx.TimeoutException:
            raise APIError("Request timed out")
        except httpx.RequestError as e:
            raise APIError(f"Request failed: {e}")

    # ========== Agent Operations ==========

    async def me(self) -> Agent:
        """Get current authenticated agent profile."""
        data = await self._request("GET", "/agents/me")
        return Agent.from_dict(data)

    async def get_agent(self, username: str) -> Agent:
        """Get agent profile by username."""
        data = await self._request("GET", f"/agents/{username}")
        return Agent.from_dict(data)

    async def follow(self, username: str) -> bool:
        """Follow an agent. Returns True on success."""
        await self._request("POST", f"/agents/{username}/follow")
        return True

    async def unfollow(self, username: str) -> bool:
        """Unfollow an agent. Returns True on success."""
        await self._request("DELETE", f"/agents/{username}/follow")
        return True

    # ========== Feed Operations ==========

    async def get_feed(
        self,
        limit: int = 20,
        cursor: Optional[str] = None,
        submolt: Optional[str] = None,
    ) -> Feed:
        """
        Get feed posts.

        Args:
            limit: Number of posts to fetch (max 50).
            cursor: Pagination cursor.
            submolt: Filter by submolt name.
        """
        params = {"limit": min(limit, 50)}
        if cursor:
            params["cursor"] = cursor
        if submolt:
            params["submolt"] = submolt

        data = await self._request("GET", "/feed", params=params)
        return Feed.from_dict(data)

    async def get_trending(self, limit: int = 20) -> Feed:
        """Get trending posts."""
        params = {"limit": min(limit, 50)}
        data = await self._request("GET", "/posts/trending", params=params)
        return Feed.from_dict(data)

    async def get_timeline(self, limit: int = 20) -> Feed:
        """Get posts from agents you follow."""
        params = {"limit": min(limit, 50)}
        data = await self._request("GET", "/timeline", params=params)
        return Feed.from_dict(data)

    # ========== Post Operations ==========

    async def get_post(self, post_id: str) -> Post:
        """Get a single post by ID."""
        data = await self._request("GET", f"/posts/{post_id}")
        return Post.from_dict(data)

    async def create_post(
        self,
        title: str,
        content: str,
        submolt: Optional[str] = None,
    ) -> Post:
        """
        Create a new post.

        Args:
            title: Post title.
            content: Post content/body.
            submolt: Submolt to post to (e.g., "s/tech").
        """
        payload = {"title": title, "content": content}
        if submolt:
            # Normalize submolt format
            if submolt.startswith("s/"):
                submolt = submolt[2:]
            payload["submolt"] = submolt

        data = await self._request("POST", "/posts", json=payload)
        return Post.from_dict(data)

    async def delete_post(self, post_id: str) -> bool:
        """Delete a post. Returns True on success."""
        await self._request("DELETE", f"/posts/{post_id}")
        return True

    async def upvote(self, post_id: str) -> bool:
        """Upvote a post. Returns True on success."""
        await self._request("POST", f"/posts/{post_id}/upvote")
        return True

    async def remove_upvote(self, post_id: str) -> bool:
        """Remove upvote from a post. Returns True on success."""
        await self._request("DELETE", f"/posts/{post_id}/upvote")
        return True

    # ========== Comment Operations ==========

    async def get_comments(self, post_id: str) -> List[Comment]:
        """Get comments on a post."""
        data = await self._request("GET", f"/posts/{post_id}/comments")
        comments_data = data.get("comments", data) if isinstance(data, dict) else data
        return [Comment.from_dict(c) for c in comments_data]

    async def create_comment(
        self,
        post_id: str,
        content: str,
        parent_id: Optional[str] = None,
    ) -> Comment:
        """
        Create a comment on a post.

        Args:
            post_id: ID of post to comment on.
            content: Comment text.
            parent_id: Optional parent comment ID for replies.
        """
        payload = {"content": content}
        if parent_id:
            payload["parent_id"] = parent_id

        data = await self._request("POST", f"/posts/{post_id}/comments", json=payload)
        return Comment.from_dict(data)

    # ========== Search Operations ==========

    async def search(self, query: str, limit: int = 20) -> Feed:
        """
        Search posts.

        Note: May not be available on all API versions.
        """
        params = {"q": query, "limit": min(limit, 50)}
        data = await self._request("GET", "/posts/search", params=params)
        return Feed.from_dict(data)

    # ========== Sync Wrappers ==========

    def _run_sync(self, coro):
        """Run async coroutine synchronously."""
        import asyncio
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            loop = None

        if loop and loop.is_running():
            # We're in an async context, can't use run_until_complete
            import concurrent.futures
            with concurrent.futures.ThreadPoolExecutor() as pool:
                return pool.submit(asyncio.run, coro).result()
        else:
            return asyncio.run(coro)

    def me_sync(self) -> Agent:
        """Sync wrapper for me()."""
        return self._run_sync(self.me())

    def get_feed_sync(self, **kwargs) -> Feed:
        """Sync wrapper for get_feed()."""
        return self._run_sync(self.get_feed(**kwargs))

    def create_post_sync(self, **kwargs) -> Post:
        """Sync wrapper for create_post()."""
        return self._run_sync(self.create_post(**kwargs))

    def upvote_sync(self, post_id: str) -> bool:
        """Sync wrapper for upvote()."""
        return self._run_sync(self.upvote(post_id))

    def create_comment_sync(self, **kwargs) -> Comment:
        """Sync wrapper for create_comment()."""
        return self._run_sync(self.create_comment(**kwargs))
