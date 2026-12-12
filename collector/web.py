"""공개 페이지를 받아 오는 최소한의 도구."""
import json
import time
import urllib.error
import urllib.request

HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; pharma-wiki)"}


def get(url, tries=3, timeout=60, max_bytes=50_000_000):
    for n in range(1, tries + 1):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=HEADERS), timeout=timeout) as r:
                data = r.read(max_bytes + 1)
            if len(data) > max_bytes:
                raise ValueError(f"파일이 너무 큽니다: {url}")
            return data
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            # 404처럼 다시 시도해도 같은 오류는 바로 알린다
            if n == tries or (isinstance(e, urllib.error.HTTPError) and e.code < 500 and e.code != 429):
                raise
            time.sleep(5 * n)


def post_json(url, data, tries=3, timeout=60):
    """JSON을 글자로 보내고 응답 본문을 돌려준다. 구글 Apps Script는 302로 결과 주소를 주며, urllib이 GET으로 따라간다.

    Content-Type을 text/plain으로 보내는 것은 사이트의 mail.js와 같다(Apps Script가 그대로 받는다).
    """
    body = json.dumps(data).encode()
    for n in range(1, tries + 1):
        try:
            req = urllib.request.Request(url, data=body, headers={**HEADERS, "Content-Type": "text/plain;charset=utf-8"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read(20_000_000)
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            if n == tries or (isinstance(e, urllib.error.HTTPError) and e.code < 500 and e.code != 429):
                raise
            time.sleep(5 * n)
