# -------------------------------
# 예배순서 자동화: 고정 구조 설정
# -------------------------------
# 아래 인덱스/구간은 최초 기준 템플릿 업로드 시의 85장짜리 실제 파일 구조를 분석해서 얻은 값입니다.
# (0-based, Slides API 기준)

SECTION_ORDER = ["hymn1", "reading", "hymn2", "scripture1", "special", "scripture2", "hymn3"]

DEFAULT_SECTION_RANGES = {
    "hymn1": {"start": 4, "count": 2},
    "reading": {"start": 7, "count": 5},
    "hymn2": {"start": 19, "count": 6},
    "scripture1": {"start": 27, "count": 7},
    "special": {"start": 35, "count": 10},
    "scripture2": {"start": 46, "count": 16},
    "hymn3": {"start": 63, "count": 8},
}

# 말씀 PPT 안에서 "성경읽기"와 "설교 중 인용 성구"를 구분하는 표식 슬라이드의 텍스트
SPLIT_MARKER_TEXT = "@@split@@"

# 매주 텍스트만 바뀌는 고정 슬라이드들의 인덱스 (section 교체 대상이 아닌, 번호/이름 텍스트만 갱신)
FIXED_TEXT_SLIDE_INDICES = {
    "hymn1": 3,
    "hymn2": 18,
    "hymn3": 62,
    "reading": 6,
    "prayer": 25,
    "announce1": 73,
    "announce2": 74,
}

# 기준 템플릿 최초 등록 시, 각 고정 텍스트 슬라이드에서 찾을 기대 문자열 (셰이프 자동 탐지용)
EXPECTED_TEXT_MATCH = {
    "hymn1": "1장",
    "hymn2": "90장",
    "hymn3": "325장",
    "prayer": "문준성 집사",
}
