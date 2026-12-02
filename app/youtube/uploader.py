from __future__ import annotations

import logging
import time
from datetime import datetime
from pathlib import Path
from typing import Any

import httplib2
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from googleapiclient.http import MediaFileUpload

from app.config import get_settings
from app.database import Repository, session_scope
from app.database.models import VideoPrivacy, YouTubeUpload
from app.youtube.oauth import YouTubeOAuth

logger = logging.getLogger(__name__)


class YouTubeUploader:
    def __init__(self, oauth: YouTubeOAuth | None = None) -> None:
        self.oauth = oauth or YouTubeOAuth()
        self.settings = get_settings()

    def _youtube(self):
        creds = self.oauth.load_credentials()
        if not creds:
            raise RuntimeError("YouTube OAuth required")
        return build("youtube", "v3", credentials=creds)

    def upload_video(
        self,
        video_asset_id: int,
        file_path: Path,
        metadata: dict[str, Any],
        *,
        privacy: str | None = None,
        publish_at: datetime | None = None,
        thumbnail_path: Path | None = None,
        force: bool = False,
        format_mode: str = "long",
    ) -> dict[str, Any]:
        privacy = privacy or self.settings.privacy_mode
        if self.settings.emergency_stop:
            raise RuntimeError("Emergency stop is enabled")

        limit = (
            self.settings.max_daily_short_uploads
            if format_mode == "short"
            else self.settings.max_daily_uploads
        )
        with session_scope() as session:
            if not force and Repository(session).uploads_today_count(format_mode=format_mode) >= limit:
                raise RuntimeError("Maximum daily uploads reached")

        youtube = self._youtube()
        body: dict[str, Any] = {
            "snippet": {
                "title": metadata["title"][:100],
                "description": metadata.get("description", ""),
                "tags": metadata.get("tags", [])[:500],
                "categoryId": str(metadata.get("category_id", "24")),
            },
            "status": {
                "privacyStatus": privacy,
                "selfDeclaredMadeForKids": False,
            },
        }
        if publish_at and privacy != "private":
            body["status"]["publishAt"] = publish_at.isoformat().replace("+00:00", "Z")
            body["status"]["privacyStatus"] = "private"  # required until publish time

        media = MediaFileUpload(
            str(file_path),
            chunksize=self.settings.youtube_upload_chunk_size,
            resumable=True,
            mimetype="video/*",
        )

        request = youtube.videos().insert(part="snippet,status", body=body, media_body=media)
        response = None
        errors: list[str] = []
        max_retries = 5
        for attempt in range(max_retries):
            try:
                while response is None:
                    status, response = request.next_chunk()
                    if status:
                        logger.info("Upload progress: %.1f%%", status.progress() * 100)
                break  # success
            except HttpError as exc:
                errors.append(str(exc))
                raise
            except (TimeoutError, OSError, Exception) as exc:
                wait = 2 ** attempt
                logger.warning(
                    "Upload attempt %s/%s failed (%s): %s — retrying in %ss",
                    attempt + 1, max_retries, type(exc).__name__, exc, wait,
                )
                errors.append(f"attempt {attempt + 1}: {exc}")
                if attempt == max_retries - 1:
                    raise
                time.sleep(wait)
                # Rebuild youtube client + request to get a fresh connection
                youtube = self._youtube()
                request = youtube.videos().insert(
                    part="snippet,status", body=body, media_body=media
                )

        video_id = response["id"]
        url = f"https://www.youtube.com/watch?v={video_id}"

        thumb_status = "skipped"
        if thumbnail_path and thumbnail_path.exists():
            try:
                tmedia = MediaFileUpload(str(thumbnail_path), mimetype="image/jpeg")
                youtube.thumbnails().set(videoId=video_id, media_body=tmedia).execute()
                thumb_status = "uploaded"
            except HttpError as exc:
                thumb_status = "failed"
                errors.append(f"thumbnail: {exc}")

        with session_scope() as session:
            row = YouTubeUpload(
                video_asset_id=video_asset_id,
                youtube_video_id=video_id,
                youtube_url=url,
                title=metadata["title"][:100],
                description=metadata.get("description", ""),
                tags=metadata.get("tags", []),
                category_id=str(metadata.get("category_id", "24")),
                privacy=VideoPrivacy(privacy),
                scheduled_publish_at=publish_at,
                upload_status="completed",
                thumbnail_status=thumb_status,
                api_errors={"errors": errors} if errors else None,
                uploaded_at=datetime.utcnow(),
            )
            session.add(row)
            session.flush()
            upload_id = row.id
            Repository(session).audit(
                "video_uploaded", "youtube_upload", str(upload_id), {"video_id": video_id}
            )

        return {
            "id": upload_id,
            "youtube_video_id": video_id,
            "youtube_url": url,
            "thumbnail_status": thumb_status,
            "api_errors": errors or None,
        }
