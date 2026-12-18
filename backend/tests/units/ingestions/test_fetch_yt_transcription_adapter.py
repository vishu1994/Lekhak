import pytest
from unittest.mock import Mock, create_autospec
from requests.exceptions import HTTPError

from services.fetch_yt_caption import (
    YoutubeTranscriptionApiAdapter,
)

from exceptions.fetch_caption import (
    CaptionsNotFoundError,
    CaptionsDisabledError,
    InvalidVideoIdError,
    VideoUnavailableError,
    TranscriptFetchError,
)

from youtube_transcript_api import (
    AgeRestricted,
    InvalidVideoId,
    IpBlocked,
    NoTranscriptFound,
    RequestBlocked,
    TranscriptsDisabled,
    VideoUnavailable,
    YouTubeRequestFailed,
    YouTubeTranscriptApi,
    YouTubeTranscriptApiException,
)


@pytest.fixture
def mock_library():
    return create_autospec(YouTubeTranscriptApi, instance=True)


@pytest.fixture
def adapter(mock_library):
    return YoutubeTranscriptionApiAdapter(
        library=mock_library
    )


def test_fetch_transcript_success(adapter, mock_library):
    # Arrange
    mock_result = Mock()
    mock_result.language_code = "en"
    mock_result.is_generated = False

    mock_result.__iter__ = Mock(return_value=iter([
        Mock(text="Hello", start=0.0, duration=2.0),
        Mock(text="Python", start=2.0, duration=3.0),
    ]))

    mock_library.fetch.return_value = mock_result

    # Act
    result = adapter.fetch("video_id")

    # Assert
    mock_library.fetch.assert_called_once_with(
        "video_id",
        languages=["en"]
    )

    assert result.language_code == "en"
    assert result.is_generated is False
    assert len(result.segments) == 2

    assert result.segments[0].text == "Hello"
    assert result.segments[0].start == 0.0
    assert result.segments[0].duration == 2.0

    assert result.segments[1].text == "Python"



def test_captions_disabled(adapter, mock_library):
    # Arrange
    mock_library.fetch.side_effect = TranscriptsDisabled("video_id")

    # Act & Assert
    with pytest.raises(CaptionsDisabledError):
        adapter.fetch("video_id", ["en"])

    mock_library.fetch.assert_called_once_with(
        "video_id",
        languages=["en"],
    )


def test_captions_not_found(adapter, mock_library):
    # Arrange
    mock_library.fetch.side_effect = NoTranscriptFound(
        "video_id", ["en"], []
    )

    # Act & Assert
    with pytest.raises(CaptionsNotFoundError):
        adapter.fetch("video_id", ["en"])

    mock_library.fetch.assert_called_once_with(
        "video_id",
        languages=["en"],
    )


def test_invalid_video_id(adapter, mock_library):
    # Arrange
    mock_library.fetch.side_effect = InvalidVideoId("video_id")

    # Act & Assert
    with pytest.raises(InvalidVideoIdError):
        adapter.fetch("video_id", ["en"])

    mock_library.fetch.assert_called_once_with(
        "video_id",
        languages=["en"],
    )


@pytest.mark.parametrize(
    "library_exc,expected_exc",
    [
        (VideoUnavailable("video_id"), VideoUnavailableError),
        (AgeRestricted("video_id"), VideoUnavailableError),
        (IpBlocked("video_id"), TranscriptFetchError),
        (RequestBlocked("video_id"), TranscriptFetchError),
        (YouTubeRequestFailed("video_id", HTTPError("503")), TranscriptFetchError),
        (YouTubeTranscriptApiException("boom"), TranscriptFetchError),
    ],
)
def test_adapter_maps_youtube_exceptions(
    adapter,
    mock_library,
    library_exc,
    expected_exc,
):
    mock_library.fetch.side_effect = library_exc

    with pytest.raises(expected_exc):
        adapter.fetch("video_id", ["en"])

    mock_library.fetch.assert_called_once_with(
        "video_id",
        languages=["en"],
    )


def test_languages_string_raises_type_error(adapter, mock_library):
    with pytest.raises(TypeError):
        adapter.fetch("video_id", "en")

    mock_library.fetch.assert_not_called()


def test_empty_languages_raises_value_error(adapter, mock_library):
    with pytest.raises(ValueError):
        adapter.fetch("video_id", [])

    mock_library.fetch.assert_not_called()
