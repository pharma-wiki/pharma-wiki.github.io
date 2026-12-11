"""글자가 들어 있는 PDF에서 본문을 뽑는다."""
import io

from pypdf import PdfReader

MAX_PAGES = 400


def text(data, max_chars):
    """(본문, 잘렸는지 여부). 목차의 점선처럼 뜻 없는 줄은 줄인다."""
    pages = PdfReader(io.BytesIO(data)).pages
    parts, used = [], 0
    for i, page in enumerate(pages):
        if i >= MAX_PAGES or used >= max_chars:
            return "\n".join(parts)[:max_chars], True
        t = (page.extract_text() or "").replace("·" * 4, "").strip()
        parts.append(t)
        used += len(t)
    s = "\n".join(parts).strip()
    if not s:
        raise ValueError("PDF에서 글자를 찾지 못했습니다")
    return s[:max_chars], len(s) > max_chars
