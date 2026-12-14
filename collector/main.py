"""수집기 실행: python -m collector.main

출처를 하나씩 돌며 새 공지나 바뀐 공지만 요약해 data/ 아래 파일을 갱신한다.
한 출처가 실패해도 나머지는 계속하고, 실패가 있으면 종료 코드 1로 끝난다.
"""
import datetime as dt
import json
import os
import pathlib
import re
import sys
import traceback

from collector import summarize as ai
from collector.sources import eu_gmp, fda, intl, jp, jp_notice, kp, mail, mfds_guide, mhra

ROOT = pathlib.Path(__file__).resolve().parent.parent
SOURCES = {"kp_final": kp, "kp_notice": kp, "guide_officer": mfds_guide, "guide_public": mfds_guide, "mhra": mhra, "jp_draft": jp, "jp_notice": jp_notice,
           "ep_mail": mail, "usp_mail": mail, "ich": intl, "ema": intl, "pics": intl, "fda_guide": fda, "eu_gmp": eu_gmp}
KEEP = ("title", "head", "topic", "sum", "items", "gen", "chg", "todo", "eff")
NAMED = "개정 대상, 바뀐 내용은 원문 확인"


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def reason(e):
    return f"{type(e).__name__}: {e}"[:200]


def fill_names(n, text):
    """AI가 빠뜨린 품목과 시험법 이름을 원문에서 뽑은 목록으로 채운다."""
    find = getattr(SOURCES[n.pop("source")], "named", None)
    if not find:
        return
    items, gen = find(text)
    flat = {ai._flat(ko) for _, ko in items}
    for en, ko in items:
        # 이름 끝의 제형을 빠뜨린 경우(… 건조엑스 → … 건조엑스 정)는 새 줄을 만들지 않고 이름만 고친다
        old = next((i for i in n["items"] if ai._flat(i[1]) == ai._flat(ko)), None) or next(
            (i for i in n["items"] if ai._flat(i[1]) not in flat and ai._flat(ko).startswith(ai._flat(i[1]))), None)
        if old:
            old[0], old[1] = old[0] or en, ko
        else:
            n["items"].append([en, ko, NAMED])
    n["gen"] += [f"{g} ({NAMED})" for g in gen if not any(ai._flat(x).startswith(ai._flat(g)) for x in n["gen"])]


def build(entry, now, cfg, api, old=None):
    """공지 하나를 notices.json 형식으로 만든다. (공지, 처리 상태, 첨부 오류)를 돌려준다."""
    n, state, error, text = _build(entry, now, cfg, api, old)
    source = SOURCES[n["source"]]
    if hasattr(source, "finish"):
        n.pop("source")
        state = finish(source, n, entry, state, cfg, api)
    else:
        fill_names(n, text)
    return n, state, error


def finish(source, n, entry, state, cfg, api):
    """품목 목록을 원문 표에서 바로 만드는 출처(JP). 용어 번역은 요약이 끝난 뒤에만 하고,
    번역을 못 하면 다음 실행에서 다시 하도록 pending으로 둔다. 그동안은 일본어 이름으로 싣는다."""
    out = {"state": state}

    def translate(terms):
        if state != "done":
            return {}
        if api["error"] or api["left"] <= 0:
            out["state"] = "pending"
            return {}
        api["left"] -= 1
        try:
            return ai.translate(terms, cfg, down=api["down"])
        except ai.Unavailable as e:
            api.update(error=str(e), temporary=e.temporary)
            out["state"] = "pending"
        except ai.Invalid as e:
            print(f"::warning::{entry['id']} 용어 번역 검증 실패: {e}")
        return {}
    source.finish(n, entry, translate)
    return out["state"]


def _build(entry, now, cfg, api, old):
    try:
        (text, partial), error = SOURCES[entry["source"]].source_text(entry, cfg["source_max_chars"]), None
    except Exception as e:
        # 첨부를 못 읽어도 제목과 링크는 싣고, 실패는 출처 상태에 남긴다
        traceback.print_exc()
        text, partial, error = entry["body"], False, f"첨부 처리 실패 ({entry['short']}) {reason(e)}"
    eff, est, issued = SOURCES[entry["source"]].dates(entry, text)
    n = {
        "id": entry["id"], "cat": entry["cat"], "ph": entry["ph"], "kind": entry["kind"], "title": entry["title"], "short": entry["short"],
        "posted": entry["posted"], "eff": eff, "est": est, "url": entry["url"],
        "head": None, "topic": None, "sum": None, "items": [], "gen": [], "chg": [], "todo": {},
        "src": "auto", "source": entry["source"], "collected": now, "hash": entry["hash"],
    }
    if old and old.get("hash") == entry["hash"] and old.get("sum"):
        # 같은 원문을 다시 요약하는 동안에는 이전 요약을 보여 준다
        n.update({k: old[k] for k in KEEP if k in old})
    if entry["all"]:
        n["all"] = entry["all"]
    if entry.get("postedNote"):
        n["postedNote"] = entry["postedNote"]  # 게시일을 날짜까지 알 수 없을 때 화면에 대신 쓰는 말
    if partial:
        n["partial"] = True
    if error or api["error"] or api["left"] <= 0:
        return n, "pending", error, text
    api["left"] -= 1
    try:
        s = ai.summarize(entry, text, cfg, known_dates=(eff, issued), down=api["down"])
    except ai.Unavailable as e:
        api.update(error=str(e), temporary=e.temporary)
        return n, "pending", None, text
    except ai.Invalid as e:
        print(f"::warning::{entry['id']} 요약 검증 실패: {e}")
        return n, "failed", None, text
    n.update({k: s[k] for k in KEEP if k != "eff"})
    if not re.search("[가-힣]", n["short"]):
        n["short"] = s["title"]  # 해외 글은 목록에서도 한국어 제목으로 보인다
    if not eff and entry["cat"] == "공정서" and entry["kind"] != "행정예고":
        n["eff"] = s["eff"]
    return n, "done", None, text


def run(data=ROOT / "data", cfg=None):
    cfg = cfg or load(ROOT / "collector" / "config.json")
    now = dt.datetime.now(kp.KST).isoformat(timespec="seconds")
    notices = {n["id"]: n for n in load(data / "notices.json")}
    seen, status = load(data / "seen.json"), load(data / "status.json")
    api = {"error": None if os.environ.get("GEMINI_API_KEY") else "API 키가 등록되지 않았습니다", "down": {}, "temporary": False, "left": cfg["summary_max_per_run"]}
    failed = False

    for s in status["sources"]:
        if s["id"] not in SOURCES:
            continue
        s["last_attempt"] = now
        try:
            total, entries = SOURCES[s["id"]].fetch(s["id"])
            print(f"{s['name']}: 전체 {total}건, 고른 글 {len(entries)}건")
            errors = []
            for e in entries:
                old = seen.get(e["id"], {})
                # 요약 형식이 바뀌면 같은 원문도 한 번 더 요약한다
                same = old.get("hash") == e["hash"] and old.get("ver", 1) == ai.VERSION
                tries = old.get("tries", 0) if same else 0
                if same and (old["state"] == "done" or tries >= cfg["summary_max_tries"]):
                    continue
                print(f"- {e['title']}")
                notice, state, error = build({**e, "source": s["id"]}, now, cfg, api, notices.get(e["id"]))
                if error:
                    errors.append(error)
                notices[e["id"]] = notice
                seen[e["id"]] = {"hash": e["hash"], "state": state, "tries": tries + (state == "failed"), "ver": ai.VERSION}
                if state == "pending":
                    seen[e["id"]]["since"] = (old.get("since") if same else None) or now
            if errors:
                raise RuntimeError("; ".join(errors))
            s.update(last_success=now, error=None)
        except Exception as err:
            traceback.print_exc()
            s["error"] = reason(err)
            failed = True

    # 서버 혼잡은 다음 실행에서 풀리는 일이 많으므로, 하루 넘게 밀렸을 때만 실패로 알린다
    waiting = [v["since"] for v in seen.values() if v.get("since")]
    late = api["error"] and any(dt.datetime.fromisoformat(now) - dt.datetime.fromisoformat(w) > dt.timedelta(hours=24) for w in waiting)
    if api["error"] and api["temporary"] and not late:
        print(f"::warning::요약 {len(waiting)}건은 다음 실행으로 미룸: {api['error']}")
        api["error"] = None
    status["summary"] = {"model": cfg["summary_models"][0], "pending": len(waiting), "error": api["error"]}
    rows = sorted(notices.values(), key=lambda n: (n["posted"], n["id"]), reverse=True)
    out = "[\n" + ",\n".join("  " + json.dumps(n, ensure_ascii=False) for n in rows) + "\n]\n"
    (data / "notices.json").write_text(out, encoding="utf-8", newline="\n")
    for name, value in (("seen.json", seen), ("status.json", status)):
        (data / name).write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    if api["error"]:
        print(f"::error::요약 작성 실패: {api['error']}")
    return 1 if failed or api["error"] else 0


if __name__ == "__main__":
    sys.exit(run())
