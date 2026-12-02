import pytest
from unittest.mock import Mock

from backend.services.fetch_yt_caption import (
    YoutubeTranscriptionApiAdapter,
)

from backend.exceptions.fetch_caption import (
    CaptionsNotFoundError,
    CaptionsDisabledError,
    InvalidVideoIdError,
)

from youtube_transcript_api._errors import (
    TranscriptsDisabled,
    NoTranscriptFound,
    InvalidVideoId
)

@pytest.fixture
def mock_library():
    return Mock()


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
    # Configure the external API to raise NoTranscriptFound.
    mock_library.fetch.side_effect = TranscriptsDisabled("Caption not found.")
    # Act & Assert
    # Verify that adapter raises CaptionsDisabledError.

    with pytest.raises(CaptionsDisabledError): 
        adapter.fetch("video_id",["en"])

    mock_library.fetch.assert_called_once_with(
        "video_id",
        languages=["en"]
    )
    


def test_captions_not_found(adapter, mock_library):
    # Arrange
    # Configure the external API to raise TranscriptsDisabled.
    mock_library.fetch.side_effect = NoTranscriptFound(
        "video_id",["en"],[]
        )
    # Act & Assert
    # Verify that adapter raises CaptionsNotFoundError.

    with pytest.raises(CaptionsNotFoundError): 
        adapter.fetch("video_id",["en"])

    mock_library.fetch.assert_called_once_with(
        "video_id",
        languages=["en"]
    )


def test_video_unavailable(adapter, mock_library):
    # Arrange
    # Configure the external API to raise VideoUnavailable.
    mock_library.fetch.side_effect = InvalidVideoId("Video is not found.")

    # Act & Assert
    # Verify that adapter raises VideoUnavailableError.
    with pytest.raises(InvalidVideoIdError): 
            adapter.fetch("video_id",["en"])
    
    mock_library.fetch.assert_called_once_with(
        "video_id",
        languages=["en"]
    )
