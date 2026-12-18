from .base import AppError


class YouTubeCaptionError(AppError):
    """Base exception for YouTube caption errors."""


class InvalidYouTubeURLError(YouTubeCaptionError):
    """Invalid or unsupported YouTube URL."""


class CaptionsNotFoundError(YouTubeCaptionError):
    """Requested transcript was not found."""


class CaptionsDisabledError(YouTubeCaptionError):
    """Captions are disabled for the video."""



class InvalidVideoIdError(YouTubeCaptionError):
    """Video Id is invalid."""


class VideoUnavailableError(YouTubeCaptionError):
    """Video is unavailable or restricted."""


class TranscriptFetchError(YouTubeCaptionError):
    """Failed to reach YouTube transcript service"""