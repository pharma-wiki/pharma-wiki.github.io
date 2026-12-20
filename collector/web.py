"""공개 페이지를 받아 오는 최소한의 도구."""
import json
import time
import urllib.error
import urllib.parse
import urllib.request

HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; pharma-wiki)"}

# 이번 실행에서 세 번 모두 접속이 안 된 서버. 식약처처럼 한 서버에서 여러 곳을 받을 때
# 같은 서버를 출처마다 3분씩 다시 기다리지 않고 바로 실패로 기록한다(실패 기록과 알림은 그대로).
DOWN = set()


def _host(url):
    return urllib.parse.urlsplit(url).hostname or ""


def _skip(url):
    if _host(url) in DOWN:
        raise urllib.error.URLError(f"이번 실행에서 앞서 {_host(url)} 접속이 되지 않아 다시 시도하지 않음")


def _unreachable(url, e):
    """HTTP 응답(404, 500 등)이 아니라 서버에 닿지 못한 경우만 기억한다."""
    if not isinstance(e, urllib.error.HTTPError):
        DOWN.add(_host(url))


def get(url, tries=3, timeout=60, max_bytes=50_000_000):
    _skip(url)
    for n in range(1, tries + 1):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=HEADERS), timeout=timeout) as r:
                data = r.read(max_bytes + 1)
            if len(data) > max_bytes:
                raise ValueError(f"파일이 너무 큽니다: {url}")
            return data
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            # 404처럼 다시 시도해도 같은 오류는 바로 알린다
            if n == tries:
                _unreachable(url, e)
                raise
            if isinstance(e, urllib.error.HTTPError) and e.code < 500 and e.code != 429:
                raise
            time.sleep(5 * n)


def post_json(url, data, tries=3, timeout=60):
    """JSON을 글자로 보내고 응답 본문을 돌려준다. 구글 Apps Script는 302로 결과 주소를 주며, urllib이 GET으로 따라간다.

    Content-Type을 text/plain으로 보내는 것은 사이트의 mail.js와 같다(Apps Script가 그대로 받는다).
    """
    _skip(url)
    body = json.dumps(data).encode()
    for n in range(1, tries + 1):
        try:
            req = urllib.request.Request(url, data=body, headers={**HEADERS, "Content-Type": "text/plain;charset=utf-8"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read(20_000_000)
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            if n == tries:
                _unreachable(url, e)
                raise
            if isinstance(e, urllib.error.HTTPError) and e.code < 500 and e.code != 429:
                raise
            time.sleep(5 * n)
