import urllib.error

import pytest

from collector import web


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    monkeypatch.setattr(web, "DOWN", set())
    monkeypatch.setattr(web.time, "sleep", lambda _s: None)


def fake_urlopen(calls, error):
    def urlopen(req, timeout=None):
        calls.append(req.full_url)
        raise error
    return urlopen


def test_unreachable_host_is_not_waited_for_again(monkeypatch):
    calls = []
    monkeypatch.setattr(web.urllib.request, "urlopen", fake_urlopen(calls, urllib.error.URLError(TimeoutError("timed out"))))
    with pytest.raises(urllib.error.URLError):
        web.get("https://www.mfds.go.kr/a")
    assert len(calls) == 3
    with pytest.raises(urllib.error.URLError, match="다시 시도하지 않음"):
        web.get("https://www.mfds.go.kr/b")
    assert len(calls) == 3  # 두 번째 출처는 접속하지 않고 바로 실패
    with pytest.raises(urllib.error.URLError):
        web.get("https://www.pmda.go.jp/c")  # 다른 서버는 그대로 시도한다
    assert len(calls) == 6


def test_http_error_does_not_mark_host_down(monkeypatch):
    calls = []
    err = urllib.error.HTTPError("https://www.mfds.go.kr/a", 500, "err", {}, None)
    monkeypatch.setattr(web.urllib.request, "urlopen", fake_urlopen(calls, err))
    with pytest.raises(urllib.error.HTTPError):
        web.get("https://www.mfds.go.kr/a")
    assert web.DOWN == set()
