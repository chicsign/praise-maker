import requests
from googleapiclient.discovery import build

from services.service_order_config import (
    SPLIT_MARKER_TEXT,
    FIXED_TEXT_SLIDE_INDICES,
    EXPECTED_TEXT_MATCH,
)


def find_file_by_number(creds, folder_id, number):
    # 폴더 안에서 확장자를 뗀 파일명이 번호와 정확히 일치하는 파일만 찾습니다 (예: "60.pptx" -> "60").
    drive_service = build('drive', 'v3', credentials=creds)
    target = str(number).strip()
    # files.list는 pageSize를 안 주면 한 번에 100개만 돌려주므로(찬송가 645개, 교독문 136개),
    # nextPageToken이 끊길 때까지 페이지를 넘기며 찾아야 번호가 뒤쪽인 파일도 놓치지 않습니다.
    page_token = None
    while True:
        results = drive_service.files().list(
            q=f"'{folder_id}' in parents and trashed=false",
            fields="nextPageToken, files(id, name)",
            pageSize=1000,
            pageToken=page_token,
        ).execute()
        for f in results.get("files", []):
            base_name = f["name"].rsplit(".", 1)[0].strip()
            if base_name == target:
                return f["id"]
        page_token = results.get("nextPageToken")
        if not page_token:
            return None


def _shape_text(page_element):
    shape = page_element.get("shape")
    if not shape:
        return None
    text_elements = shape.get("text", {}).get("textElements", [])
    return "".join(te.get("textRun", {}).get("content", "") for te in text_elements if te.get("textRun"))


def _get_slides(creds, presentation_id):
    slides_service = build('slides', 'v1', credentials=creds, static_discovery=False)
    presentation = slides_service.presentations().get(presentationId=presentation_id).execute()
    return slides_service, presentation.get("slides", [])


def find_marker_split(creds, presentation_id, marker_text=SPLIT_MARKER_TEXT):
    _, slides = _get_slides(creds, presentation_id)

    marker_index = None
    for i, slide in enumerate(slides):
        slide_text = "".join(filter(None, (_shape_text(el) for el in slide.get("pageElements", []))))
        if marker_text in slide_text:
            marker_index = i
            break

    if marker_index is None:
        return list(range(len(slides))), [], False

    group1 = list(range(0, marker_index))
    group2 = list(range(marker_index + 1, len(slides)))
    return group1, group2, True


def detect_text_shapes(creds, presentation_id):
    # 최초 기준 템플릿 등록 시 한 번만 호출: 번호/이름이 들어있는 셰이프의 objectId를 찾아둡니다.
    # 이 objectId는 파일을 복사해도 그대로 유지되므로, 이후에는 텍스트 검색 없이 바로 덮어쓸 수 있습니다.
    _, slides = _get_slides(creds, presentation_id)
    shape_ids = {}

    def shapes_on(idx):
        if idx >= len(slides):
            return []
        return [(el["objectId"], _shape_text(el)) for el in slides[idx].get("pageElements", []) if _shape_text(el) is not None]

    for key in ["hymn1", "hymn2", "hymn3", "prayer"]:
        expected = EXPECTED_TEXT_MATCH[key]
        for obj_id, text in shapes_on(FIXED_TEXT_SLIDE_INDICES[key]):
            if text.strip() == expected:
                shape_ids[key] = obj_id
                break

    for obj_id, text in shapes_on(FIXED_TEXT_SLIDE_INDICES["reading"]):
        stripped = text.strip()
        if stripped == "60번":
            shape_ids["reading_no"] = obj_id
        elif "시편" in stripped:
            shape_ids["reading_sub"] = obj_id

    for key in ["announce1", "announce2"]:
        candidates = shapes_on(FIXED_TEXT_SLIDE_INDICES[key])
        if candidates:
            obj_id, _ = max(candidates, key=lambda c: len(c[1]))
            shape_ids[key] = obj_id

    return shape_ids


def replace_shape_text(creds, presentation_id, shape_id, new_text):
    slides_service = build('slides', 'v1', credentials=creds, static_discovery=False)
    requests_body = [
        {"deleteText": {"objectId": shape_id, "textRange": {"type": "ALL"}}},
        {"insertText": {"objectId": shape_id, "text": new_text}}
    ]
    slides_service.presentations().batchUpdate(presentationId=presentation_id, body={"requests": requests_body}).execute()


def call_apps_script_assemble(script_url, target_presentation_id, operations):
    response = requests.post(
        script_url,
        json={"action": "assemble_service_order", "target_presentation_id": target_presentation_id, "operations": operations},
        timeout=300
    )
    result = response.json()
    if not result.get("success"):
        raise Exception(result.get("error", "알 수 없는 오류"))
    return result["inserted_counts"]


def compute_updated_ranges(old_ranges, inserted_counts, section_order):
    new_ranges = {}
    cumulative_delta = 0
    for key in section_order:
        old = old_ranges[key]
        new_start = old["start"] + cumulative_delta
        new_count = inserted_counts.get(key, old["count"])
        new_ranges[key] = {"start": new_start, "count": new_count}
        cumulative_delta += (new_count - old["count"])
    return new_ranges
