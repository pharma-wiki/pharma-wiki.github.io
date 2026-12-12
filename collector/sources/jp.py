"""JP: PMDA 「日本薬局方原案意見募集状況」 PDF에서 그달에 새로 의견모집한 행을 모은다."""
import json
import pathlib
import unicodedata


def key(s):
    """사전 찾기용 이름. 전각과 반각, 공백 차이를 없앤다."""
    return "".join(unicodedata.normalize("NFKC", s).split())


_NAMES_FILE = pathlib.Path(__file__).resolve().parent.parent / "jp_names.json"
NAMES = json.loads(_NAMES_FILE.read_text(encoding="utf-8")) if _NAMES_FILE.exists() else {}
