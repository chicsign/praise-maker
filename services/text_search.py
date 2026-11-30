"""곡 검색 / 비슷한 곡(중복) 찾기에서 함께 쓰는 글자 정리·매칭 도구.

핵심은 '정리(normalize)': 띄어쓰기, 특수문자, 대소문자, 맥(NFD) 한글 자모 분리 같은 겉모양 차이를 없애고
글자·숫자만 남겨서 비교합니다. 그래서 "주 은혜"와 "주은혜", "Hallelujah!"와 "hallelujah"를 같게 봅니다.
"""
import difflib
import unicodedata

# 한글 음절(가~힣)의 초성 19개. 음절 코드 = 0xAC00 + (초성*21 + 중성)*28 + 종성
_CHOSEONG = "ㄱㄲㄴㄷㄸㄹㅁㅂㅃㅅㅆㅇㅈㅉㅊㅋㅌㅍㅎ"
_CHOSEONG_SET = set(_CHOSEONG)


def normalize(text):
    """NFC로 합치고 소문자로 바꾼 뒤, 글자(어느 문자든)와 숫자만 남깁니다. (공백·기호·이모지 제거)"""
    if not text:
        return ""
    s = unicodedata.normalize("NFC", str(text))
    # 전각 영문/숫자(ＡＢＣ１２３)를 일반 문자로. (NFKC는 한글 자음 'ㄱ'을 다른 자모로 바꿔 초성 검색이 깨져서 쓰지 않음)
    s = "".join(chr(ord(ch) - 0xFEE0) if "\uff01" <= ch <= "\uff5e" else ch for ch in s).casefold()
    s = unicodedata.normalize("NFC", s)
    return "".join(ch for ch in s if unicodedata.category(ch)[0] in "LN")


def _initial(ch):
    """한글 음절이면 그 초성, 아니면 글자 그대로."""
    code = ord(ch)
    if 0xAC00 <= code <= 0xD7A3:
        return _CHOSEONG[(code - 0xAC00) // 588]
    return ch


def _char_matches(token_ch, text_ch):
    if token_ch == text_ch:
        return True
    return token_ch in _CHOSEONG_SET and _initial(text_ch) == token_ch   # 'ㅈ' 은 '주','자','정'... 과 일치


def contains(token, text):
    """text 안에 token이 연속으로 들어 있나. token의 자음(ㅈㅇㅎ)은 한글 음절의 초성으로도 일치시킵니다."""
    if not token:
        return True
    if token in text:
        return True
    if not any(c in _CHOSEONG_SET for c in token):
        return False
    n, m = len(text), len(token)
    return any(all(_char_matches(token[j], text[i + j]) for j in range(m)) for i in range(n - m + 1))


def matches_query(query, song):
    """검색어가 곡(제목/태그/보유 키)과 맞는지. 검색어는 공백으로 나눈 낱말을 모두(AND) 만족해야 합니다.

    - 낱말은 정리해서 제목·태그와 비교하므로 띄어쓰기/기호/대소문자 차이를 무시합니다. (낱말 순서도 상관없음)
    - 초성 검색 가능: 'ㅈㅇㅎ' → '주 은혜임을'
    - 키 검색: 곡이 가진 모든 키(C, D, Am ...)와 비교합니다 (시작 키만이 아님)."""
    tokens = [t for t in (query or "").split() if t]
    if not tokens:
        return True
    norm_title = normalize(song.get("title", ""))
    norm_tags = [normalize(t) for t in (song.get("tags") or [])]
    keys = list((song.get("keys") or {}).keys())
    if song.get("start_key"):
        keys.append(song["start_key"])
    keys_lower = [str(k).casefold() for k in keys]

    for tok in tokens:
        norm_tok = normalize(tok)
        if not norm_tok:      # '-', '/', '#' 처럼 기호뿐인 낱말은 구분자로 보고 무시 (검색 결과를 0으로 만들지 않음)
            continue
        tok_lower = tok.casefold()
        hit = contains(norm_tok, norm_title) or any(contains(norm_tok, t) for t in norm_tags)
        if not hit:           # 'C', 'D#', 'Am' 같은 키 검색 (기호가 들어 있어 정리하지 않고 비교)
            hit = any(k.startswith(tok_lower) for k in keys_lower)
        if not hit:
            return False
    return True


def find_similar(title, songs, exclude_id=None, threshold=0.6, min_substring_len=3):
    """제목이 같거나 비슷한 곡 목록(가장 비슷한 순). 같은 곡(띄어쓰기·기호만 다른 경우 포함)이 맨 앞에 옵니다.

    - 정리한 제목이 같으면 무조건 중복.
    - 한쪽이 다른 쪽에 포함되면 비슷한 곡이지만, 포함되는 쪽이 min_substring_len(기본 3)글자 미만이면
      '주', '은혜' 같은 짧은 제목이 거의 모든 곡과 걸리므로 포함 규칙은 적용하지 않음.
    - 그 밖에는 글자 유사도(difflib)가 threshold 이상이면 비슷한 곡."""
    nt = normalize(title)
    if not nt:
        return []
    scored = []
    for s in songs:
        if exclude_id and s.get("id") == exclude_id:
            continue
        no = normalize(s.get("title", ""))
        if not no:
            continue
        if nt == no:
            scored.append((2.0, s))
            continue
        ratio = difflib.SequenceMatcher(None, nt, no).ratio()
        is_substring = (nt in no or no in nt) and min(len(nt), len(no)) >= min_substring_len
        if is_substring or ratio >= threshold:
            scored.append((max(ratio, 1.0) if is_substring else ratio, s))
    scored.sort(key=lambda x: x[0], reverse=True)
    return [s for _, s in scored]
