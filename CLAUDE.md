# Praise Maker

Streamlit 기반 교회 찬양/예배 PPT 관리 도구. Google OAuth(사용자 본인 로그인)로 Drive/Slides API를 직접 호출하고, Firebase(Firestore)에 곡 목록·콘티 기록을 저장한다.

## 기존 기능 (완성, 안정)
- 찬양곡 등록/수정 (`add_song`/`edit_song` 페이지), Key별 악보 이미지 + 공통 가사 PPT 업로드
- 악보 PPT 생성 (`create_praise_slides`, `services/google_slides_service.py`): 카트에 담은 곡들로 새 슬라이드 직접 생성
- 가사 PPT 생성 (`merge_and_upload_ppt`, app.py): 외부 Apps Script(`APPS_SCRIPT_URL`)로 여러 Google Slides를 포맷 보존하며 병합

## 진행 중 기능: 예배순서 자동화 ("예배순서 만들기")

**목표**: 매주 같은 85장짜리 주일예배 PPT에서 5개 섹션(찬송가×3, 성시교독, 말씀, 성가대 특송, 대표기도, 광고)만 번호/업로드로 갈아끼워서 자동 생성.

### 아키텍처 (이미 구현 완료, app.py + services/service_order_*.py)

1. **기준 덱 복사**: 매주 `drive.files().copy()`로 "지난주 덱"(Firestore `service_templates` 컬렉션의 최신 문서)을 복사해서 이번 주 작업 파일 생성.
2. **섹션 교체**: 찬송가/교독문/특송/말씀 내용은 고정 슬라이드 범위를 **삭제 후 외부 프레젠테이션의 슬라이드를 그 자리에 삽입**하는 방식. 이건 Google Slides REST API로는 불가능하고 **Apps Script의 `SlidesApp.insertSlide(index, foreignSlide)`만 지원**하므로, 전용 Apps Script(`apps_script/service_order_assembler.gs`)를 거쳐야 한다. (기존 가사 PPT 병합용 Apps Script와는 **별개의 새 프로젝트**로 배포할 것 — 기존 거 건드리지 않음.)
3. **섹션 범위 추적**: 매주 섹션별 슬라이드 개수가 달라지므로, Firestore에 `section_ranges`(각 섹션의 시작 인덱스+개수)를 저장해두고 다음 주 생성 시 그 값을 기준으로 삭제 범위를 계산 → Apps Script가 반환한 실제 삽입 개수로 다음 주 값을 갱신(`compute_updated_ranges`).
4. **번호/이름 텍스트**: 찬송가 번호, 교독문 번호/부제, 대표기도자 이름, 광고 내용 — 이건 슬라이드를 통째로 갈아끼우는 게 아니라, **최초 기준 템플릿 등록 시 한 번 감지해둔 특정 텍스트 셰이프(objectId)에 직접 덮어쓰기**한다(`detect_text_shapes`/`replace_shape_text`). 이 objectId는 `drive.files().copy()`를 해도 그대로 유지되므로 매주 안정적으로 재사용 가능.
5. **찬송가/교독문은 Drive 폴더에서 번호로 검색**(`find_file_by_number`, 파일명이 정확히 `{번호}`인 것), **말씀/특송은 그 주에 폼에서 업로드**한 파일을 그대로 씀. 못 찾으면 `st.dialog` 확인창("확인 필요")을 띄우고, 확인 눌러야 해당 섹션은 지난 주 내용 유지한 채로 진행.
6. **말씀 PPT 내부 2구간 분리**: 성경읽기 구간/설교 인용 구간이 같은 파일 안에 있으므로, 업로드한 파일 안에 텍스트로만 `@@split@@`이라고 적힌 구분용 슬라이드를 넣어두면 그 앞/뒤로 나눠서 각각 다른 위치에 삽입(`find_marker_split`).

### 관련 파일
- `app.py` — `show_service_order_page()`, `generate_service_order()`, 사이드바 폴더 링크, 상단 "예배순서 만들기" 버튼
- `services/service_order_config.py` — `SECTION_ORDER`, `DEFAULT_SECTION_RANGES`(최초 85장 기준 템플릿의 섹션 인덱스), `FIXED_TEXT_SLIDE_INDICES`, `EXPECTED_TEXT_MATCH`
- `services/service_order_repo.py` — Firestore `service_templates` 컬렉션 (최신 템플릿: file_id, section_ranges, text_shape_ids)
- `services/service_order_service.py` — Drive 번호 검색, 마커 분리, 텍스트 셰이프 감지/치환, Apps Script 호출, 섹션 범위 재계산
- `apps_script/service_order_assembler.gs` — **아직 미배포**. 새 Apps Script 프로젝트 만들어서 붙여넣고 웹 앱으로 배포해야 함.
- `data/responsive_readings.json` — dongtanms.kr에서 파싱한 교독문 137개 전체 텍스트(선창/후창 구분). 번호별 PPT 재생성 필요시 이 데이터가 원본.

### 지금까지 준비 완료된 것 (Google Drive, 사용자 계정)
- **교독문 폴더**: `1Hx_Nu9PcocanamlH5U4l6FBBx8eRyh-r` — 136개 전부 업로드 완료 (1~137번, 49번은 원본 자료 자체에 없음), 전부 네이티브 Google Slides 형식, "(아멘)" 마무리 반영됨.
- **찬송가 폴더**: `1Cboh4zAbFn2_F0xWMYsq2J-sHg31SDs-` — 645장 전부 업로드 완료 (yeram.org에서 "PPT 16:9 (깔끔이, 배경O)" 버전 스크래핑), 전부 네이티브 Google Slides 형식.
- **예배순서 결과물 저장 폴더**: `1GrPsKCCzNMZdiwti9Awc16o7XEkwUHin` (새로 생성, 비어있음)

### 남은 작업 (사용자 본인이 해야 함 — Claude가 대신 못 하는 부분)
1. **새 Apps Script 프로젝트 배포**: script.google.com에서 새 프로젝트 생성 → `apps_script/service_order_assembler.gs` 내용 붙여넣기 → 웹 앱으로 배포("실행: 나", "액세스: 모든 사용자") → 배포 URL 확보.
2. **환경변수 4개 등록** (Cloud Run/App Hosting 배포 설정에):
   - `HYMN_FOLDER_ID=1Cboh4zAbFn2_F0xWMYsq2J-sHg31SDs-`
   - `READING_FOLDER_ID=1Hx_Nu9PcocanamlH5U4l6FBBx8eRyh-r`
   - `SERVICE_FOLDER_ID=1GrPsKCCzNMZdiwti9Awc16o7XEkwUHin`
   - `SERVICE_APPS_SCRIPT_URL=` (1번에서 배포한 URL)
3. **최초 기준 템플릿 등록**: 앱의 "예배순서 만들기" 페이지에서, 실제 85장짜리 주일예배 PPT 파일을 업로드 → 자동으로 `DEFAULT_SECTION_RANGES` 기준 텍스트 셰이프 감지 → Firestore `service_templates`에 최초 문서 저장. 이걸 해야 이후 매주 생성이 가능해짐.
4. (선택) 찬송가 PPT는 yeram.org 원본이 1슬라이드/곡(악보 이미지)이라, 원래 85장 덱의 찬송가 섹션(여러 장)과 슬라이드 수가 다를 수 있음 — 실제 생성 결과를 한 번 보고 괜찮은지 확인 필요.

### 설계상 알아야 할 것
- 원본 85장 덱 섹션 인덱스(0-based, `DEFAULT_SECTION_RANGES`): hymn1(4,2) / reading(7,5) / hymn2(19,6) / scripture1(27,7) / special(35,10) / scripture2(46,16) / hymn3(63,8). 말씀은 scripture1+scripture2 두 구간으로 나뉘어 있음(헌금 섹션이 그 사이에 끼어있기 때문).
- 교독문 출처: dongtanms.kr의 "21세기 새찬송가 교독문(개역개정판)" 게시물 — 번호 체계가 교회 PPT의 번호와 정확히 일치함 확인됨.
- 찬송가 출처: yeram.org `/hymn/118{번호:03d}` 게시물(번호 1~645, 118000+번호로 선형 대응) — 로그인 없이 다운로드 가능, PPT 옵션 3종 중 "PPT 16:9 다운로드 (깔끔이, 배경O)" 사용.
