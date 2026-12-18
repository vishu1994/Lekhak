import re
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Iterable
from urllib.parse import urlparse, parse_qs

from youtube_transcript_api import (
    TranscriptsDisabled,
    AgeRestricted,
    InvalidVideoId,
    IpBlocked,
    NoTranscriptFound,
    RequestBlocked,
    VideoUnavailable,
    YouTubeRequestFailed,
    YouTubeTranscriptApi,
    YouTubeTranscriptApiException,
)

from app.core.logging_config import LoggingManager
from exceptions.fetch_caption import (
    InvalidYouTubeURLError,
    CaptionsNotFoundError,
    CaptionsDisabledError,
    InvalidVideoIdError,
    VideoUnavailableError,
    TranscriptFetchError,
)

logger = LoggingManager.get_logger(__name__)


@dataclass
class TranscriptSegment:
    """Represents an individual segment of a fetched transcript.

    Attributes:
        text: Text content of the transcript segment.
        start: Start time of the segment in seconds.
        duration: Duration of the segment in seconds.
    """

    text: str
    start: float
    duration: float


@dataclass
class FetchedTranscript:
    """Represents a normalized transcript returned by a transcription API.

    Attributes:
        language_code: Language code of the fetched transcript.
        is_generated: Whether the transcript was automatically generated.
        segments: List of transcript segments.
    """

    language_code: str
    is_generated: bool
    segments: list[TranscriptSegment]


@dataclass
class TranscriptResult:
    """Represents a fetched YouTube transcript associated with a video ID.

    Attributes:
        video_id: Unique identifier of the YouTube video.
        language_code: Language code of the fetched transcript.
        is_generated: Whether the transcript was automatically generated.
        segments: List of normalized transcript segments.
    """

    video_id: str
    language_code: str
    is_generated: bool
    segments: list[TranscriptSegment]


class BaseTranscriptApi(ABC):
    """Abstract interface for transcript API implementations.

    Concrete implementations must provide a fetch method that retrieves
    and normalizes transcript data.
    """

    @abstractmethod
    def fetch(
        self,
        video_id: str,
        languages: Iterable[str] = ("en",),
    ) -> FetchedTranscript:
        """Fetch a transcript for a video.

        Args:
            video_id: Unique identifier of the video.
            languages: Preferred transcript languages in priority order.

        Returns:
            A normalized FetchedTranscript object.

        Raises:
            NotImplementedError: If the method is not implemented by a subclass.
        """
        pass


class YoutubeTranscriptionApiAdapter(BaseTranscriptApi):
    """Adapts youtube-transcript-api to the application's transcript interface.

    Converts third-party transcript responses into application-level data
    models and translates third-party exceptions into application exceptions.
    """

    def __init__(self, library: YouTubeTranscriptApi | None = None) -> None:
        """Initialize the adapter with a transcript API library.

        Args:
            library: Optional transcript API library instance.
                Defaults to a new YouTubeTranscriptApi instance.
        """
        if library is None:
            library = YouTubeTranscriptApi()

        self._library = library

    def fetch(
        self,
        video_id: str,
        languages: Iterable[str] = ("en",),
    ) -> FetchedTranscript:
        """Fetch and normalize a video's transcript using YouTube's API.

        Args:
            video_id: Unique identifier of the YouTube video.
            languages: Preferred transcript languages in priority order.

        Returns:
            A FetchedTranscript containing normalized transcript data.

        Raises:
            TypeError: If languages is passed as a string instead of an
                iterable of language codes.
            ValueError: If languages is empty.
            InvalidVideoIdError: If the video ID is invalid.
            VideoUnavailableError: If the video is unavailable or restricted.
            CaptionsNotFoundError: If captions in the requested language
                are unavailable.
            CaptionsDisabledError: If captions are disabled for the video.
            TranscriptFetchError: If reaching YouTube or retrieving the
                transcript fails unexpectedly.
        """
        try:
            if isinstance(languages, str):
                raise TypeError(
                    "languages must be a list or tuple like ['en'], not a string like 'en'"
                )

            language_list = list(languages)
            if not language_list:
                raise ValueError("languages must not be empty")

            raw_result = self._library.fetch(
                video_id,
                languages=language_list,
            )

        except InvalidVideoId as exc:
            logger.warning(
                "Video is not found for this video_id=%s .",
                video_id,
            )
            raise InvalidVideoIdError("Video id might be wrong") from exc

        except (VideoUnavailable, AgeRestricted) as exc:
            logger.warning("Video is unavailable for video_id=%s.", video_id)
            raise VideoUnavailableError("Video is unavailable or restricted.") from exc

        except NoTranscriptFound as exc:
            logger.warning(
                "No transcript found for video_id=%s in requested languages.",
                video_id,
            )
            raise CaptionsNotFoundError(
                "Captions in the requested language are not available."
            ) from exc

        except TranscriptsDisabled as exc:
            logger.warning(
                "Transcript retrieval is disabled for video_id=%s.",
                video_id,
            )
            raise CaptionsDisabledError(
                "Captions are disabled for this video."
            ) from exc

        except (IpBlocked, RequestBlocked, YouTubeRequestFailed) as exc:
            logger.error(
                "YouTube request failed for video_id=%s: %s",
                video_id,
                exc,
            )
            raise TranscriptFetchError("Failed to reach YouTube transcript service.") from exc

        except YouTubeTranscriptApiException as exc:
            logger.error("Unexpected YouTube transcript error for video_id=%s: %s", video_id, exc)
            raise TranscriptFetchError("Unexpected error while fetching transcript.") from exc

        segments = [
            TranscriptSegment(
                text=segment.text,
                start=segment.start,
                duration=segment.duration,
            )
            for segment in raw_result
        ]
        logger.debug(
            "Transcript retrieved successfully from YouTube API. video_id=%s",
            video_id,
        )
        return FetchedTranscript(
            language_code=raw_result.language_code,
            is_generated=raw_result.is_generated,
            segments=segments,
        )


class YouTubeCaptionProvider:
    """Provides YouTube caption retrieval using an injected transcript API.

    Handles YouTube URL validation, video ID extraction, and transcript
    retrieval without depending on a specific third-party API implementation.
    """

    def __init__(
        self,
        api: BaseTranscriptApi,
        language: str = "en",
    ):
        """Initialize the YouTube caption provider.

        Args:
            api: Transcript API implementation used to fetch captions.
            language: Preferred language code for the transcript.
        """
        self.api = api
        self.language = language

    def _extract_video_id(self, video_url: str) -> str:
        """Extract and validate a YouTube video ID from a URL.

        Supports standard YouTube watch URLs, shortened youtu.be URLs,
        and YouTube Shorts, embed, and live URLs.

        Args:
            video_url: YouTube video URL.

        Returns:
            The extracted 11-character YouTube video ID.

        Raises:
            ValueError: If the URL is unsupported or the video ID is invalid.
        """
        logger.debug("Starting YouTube URL validation.")
        if not isinstance(video_url, str):
            raise ValueError("YouTube URL must be a string")

        video_url = video_url.strip()
        if not video_url:
            raise ValueError("YouTube URL cannot be empty")

        parsed = urlparse(video_url)
        if parsed.scheme.lower() not in {"http", "https"}:
            raise ValueError("Unsupported YouTube URL scheme")

        host = (parsed.hostname or "").lower()

        if host == "youtu.be":
            parts = [p for p in parsed.path.split("/") if p]
            video_id = parts[0] if len(parts) == 1 else ""

        elif host == "youtube.com" or host.endswith(".youtube.com"):
            if parsed.path.rstrip("/") == "/watch":
                video_id = parse_qs(parsed.query).get("v", [""])[0]

            else:
                parts = [p for p in parsed.path.split("/") if p]

                video_id = (
                    parts[1]
                    if len(parts) == 2 and parts[0] in {"shorts", "embed", "live"}
                    else ""
                )

        else:
            raise ValueError("Unsupported YouTube URL")

        if not re.fullmatch(r"[A-Za-z0-9_-]{11}", video_id):
            raise ValueError("Invalid YouTube video ID")

        logger.debug(
            "YouTube URL validated successfully. video_id=%s",
            video_id,
        )
        return video_id

    def fetch(self, video_url: str) -> TranscriptResult:
        """Fetch captions for a YouTube video.

        Extracts the video ID, validates the URL, and delegates transcript
        retrieval to the injected transcript API implementation.

        Args:
            video_url: URL of the YouTube video.

        Returns:
            A TranscriptResult containing:
                video_id: YouTube video identifier.
                language_code: Language code of the fetched transcript.
                is_generated: Whether captions were automatically generated.
                segments: List of normalized transcript segments.

        Raises:
            InvalidYouTubeURLError: If the supplied URL is invalid or unsupported.
            InvalidVideoIdError: If the video ID is invalid.
            VideoUnavailableError: If the video is unavailable or restricted.
            CaptionsNotFoundError: If captions in the requested language
                are unavailable.
            CaptionsDisabledError: If captions are disabled for the video.
            TranscriptFetchError: If reaching YouTube or retrieving the
                transcript fails unexpectedly.
        """
        try:
            video_id = self._extract_video_id(video_url)

        except (ValueError, TypeError) as exc:
            logger.error(
                "YouTube URL validation failed: %s",
                exc,
            )
            raise InvalidYouTubeURLError(f"Invalid video URL: {exc}") from exc

        # The adapter handles third-party exceptions.
        logger.info(
            "Starting transcript retrieval. video_id=%s, language=%s",
            video_id,
            self.language,
        )
        transcript = self.api.fetch(
            video_id,
            languages=[self.language],
        )
        logger.info(
            "Transcript retrieval completed successfully. video_id=%s, language=%s",
            video_id,
            transcript.language_code,
        )
        return TranscriptResult(
            video_id=video_id,
            language_code=transcript.language_code,
            is_generated=transcript.is_generated,
            segments=transcript.segments,
        )
