import pytest
from unittest.mock import create_autospec
from services.fetch_yt_caption import (
    YouTubeCaptionProvider,
    FetchedTranscript,
    TranscriptSegment,
    BaseTranscriptApi
)
from exceptions.fetch_caption import (
    InvalidYouTubeURLError,
    CaptionsNotFoundError,
    CaptionsDisabledError,
    InvalidVideoIdError,
    VideoUnavailableError,
    TranscriptFetchError,
)





@pytest.fixture
def mock_transcript_api():
    api = create_autospec(BaseTranscriptApi, instance=True)
    api.fetch.return_value = FetchedTranscript(
        language_code="en",
        is_generated=False,
        segments=[],
    )
    return api


@pytest.mark.parametrize(
    "url,expected_video_id",
    [
        ("https://www.youtube.com/watch?v=ybe6EGe_wjo", "ybe6EGe_wjo"),
        ("https://youtu.be/ybe6EGe_wjo", "ybe6EGe_wjo"),
        ("https://www.youtube.com/shorts/ybe6EGe_wjo", "ybe6EGe_wjo"),
        ("https://www.youtube.com/embed/ybe6EGe_wjo", "ybe6EGe_wjo"),
        ("https://www.youtube.com/live/ybe6EGe_wjo", "ybe6EGe_wjo"),
        ("  https://www.youtube.com/watch?v=ybe6EGe_wjo  ", "ybe6EGe_wjo"),
        ("https://www.youtube.com/watch/?v=ybe6EGe_wjo", "ybe6EGe_wjo"),
        ("https://m.youtube.com/watch?v=ybe6EGe_wjo", "ybe6EGe_wjo"),
        ("https://youtu.be/ybe6EGe_wjo?t=30", "ybe6EGe_wjo"),
    ],
)


def test_valid_yt_urls(
    mock_transcript_api,
    url,
    expected_video_id
):

    provider = YouTubeCaptionProvider(mock_transcript_api)

    result = provider.fetch(url)

    assert result.video_id == expected_video_id

    mock_transcript_api.fetch.assert_called_once_with(
        expected_video_id,
        languages=["en"]
    )


@pytest.mark.parametrize("url",[
    "https://www.google.com",
    "https://www.youtube.com/",
    "https://www.youtube.com/watch",
    "https://www.youtube.com/watch?v=invalid",
    "ftp://www.youtube.com/watch?v=ybe6EGe_wjo",
    "https://youtu.be/ybe6EGe_wjo/extra",
    "   ",
    "",
    None,
    123,
])

def test_yt_url_is_invalid(mock_transcript_api,url):

    provider = YouTubeCaptionProvider(mock_transcript_api)

    with pytest.raises(InvalidYouTubeURLError):
        provider.fetch(url)

    mock_transcript_api.fetch.assert_not_called()



@pytest.mark.parametrize(
    "exception_cls",
    [
        CaptionsNotFoundError,
        CaptionsDisabledError,
        InvalidVideoIdError,
        VideoUnavailableError,
        TranscriptFetchError,
    ],
)
def test_provider_propagates_api_errors(mock_transcript_api, exception_cls):
    url = "https://www.youtube.com/watch?v=ybe6EGe_wjo"
    mock_transcript_api.fetch.side_effect = exception_cls("api error")
    provider = YouTubeCaptionProvider(mock_transcript_api)

    with pytest.raises(exception_cls):
        provider.fetch(url)

    mock_transcript_api.fetch.assert_called_once_with(
        "ybe6EGe_wjo",
        languages=["en"],
    )


def test_captions_found(mock_transcript_api):

    # Arrange
    url = "https://www.youtube.com/watch?v=ybe6EGe_wjo"

    mock_transcript_api.fetch.return_value = FetchedTranscript(
        language_code="en",
        is_generated=False,
        segments=[
            TranscriptSegment(
                text="Hello Python",
                start=0.0,
                duration=2.5
            )
        ]
    )

    provider = YouTubeCaptionProvider(mock_transcript_api)

    # Act
    result = provider.fetch(url)

    # Assert
    assert result.video_id == "ybe6EGe_wjo"
    assert result.language_code == "en"
    assert result.is_generated is False
    assert result.segments[0].text == "Hello Python"

    mock_transcript_api.fetch.assert_called_once_with(
        "ybe6EGe_wjo",
        languages=["en"]
    )