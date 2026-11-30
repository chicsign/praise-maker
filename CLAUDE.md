# Praise Maker

Streamlit 기반 교회 찬양/예배 PPT 관리 도구. Google OAuth(사용자 본인 로그인)로 Drive/Slides API를 직접 호출하고, Firebase(Firestore)에 곡 목록·콘티 기록을 저장한다.

## 기존 기능 (완성, 안정)
- 찬양곡 등록/수정 (`add_song`/`edit_song` 페이지), Key별 악보 이미지 + 공통 가사 PPT 업로드
- 악보 PPT 생성 (`create_praise_slides`, `services/google_slides_service.py`): 카트에 담은 곡들로 새 슬라이드 직접 생성
- 가사 PPT 생성 (`merge_and_upload_ppt`, app.py): 외부 Apps Script(`APPS_SCRIPT_URL`)로 여러 Google Slides를 포맷 보존하며 병합

## 화면 구조 (app.py, `st.session_state["page"]`)
- `home` (첫 화면, 기본값): 큰 픽토그램 버튼 2개를 좌우로 나란히 배치("찬양 콘티"=queue_music 아이콘 / "예배순서"=church 아이콘, `show_home_page` + `HOME_MENU_CSS`). 모바일에서도 세로로 쌓이지 않고 한 줄 유지. 버튼 안 아이콘·글자 레이아웃은 Streamlit 내부 DOM(`button > div > span[data-has-shortcut]`)에 CSS를 건 것이라 Streamlit 버전을 올리면 깨질 수 있으니 올린 뒤 화면으로 확인할 것. 사이드바에는 로그인만.
- `main`: 찬양 콘티 만들기(곡 목록, 콘티 카트, 악보·가사 PPT 생성). 헤더의 "홈으로"로 복귀, "찬양곡 추가" → `add_song`/`edit_song`(돌아가기 → `main`). 사이드바 폴더 링크는 악보·가사 콘티 폴더만.
- `service_order`: 예배순서 만들기. "홈으로"로 복귀. 사이드바 폴더 링크는 예배순서·찬송가·교독문 폴더만.
- 사이드바의 계정/폴더 링크는 `render_account_block(folder_links)`가 공통으로 그림(`MAIN_FOLDER_LINKS`, `SERVICE_FOLDER_LINKS`). 새 화면을 추가하면 `page` 값을 하나 더 만들고 라우팅(`if st.session_state["page"] == ...` 체인)에 넣을 것. 알 수 없는 값은 `main`으로 떨어짐.
- 로컬 확인: Firebase/Google 자격증명이 없어도 `streamlit.testing.v1.AppTest`에 `services.*`를 스텁으로 끼우면 화면 이동은 검증할 수 있음(`st.rerun()` 직후 트리에 이전 화면 위젯이 한 번 남아 보이는 것은 테스트 도구 특성).

## 관리 도구: 연동 안 된 파일(고아 파일) 정리 (`services/orphan_cleanup.py` + app.py `render_orphan_cleanup_tool`)
- 위치: 찬양 콘티 화면(`main`) 맨 아래 "관리 도구 · 연동 안 된 파일 정리" 펼침 영역. 로그인 필요.
- 배경: `songs_repo.delete_song`은 Firestore 문서만 지우고, 악보 교체·PPT 교체도 이전 파일을 안 지워서 **Firebase Storage `songs/images/`의 악보 이미지**와 **Drive `PPT_FOLDER_ID` 폴더의 공통 가사 PPT**가 곡과 연결 안 된 채 남음. (예전에 비슷한 기능이 있었다고 하는데 저장소 기록 125개 커밋에는 없었음 → 새로 만든 것)
- 흐름: "연동 안 된 파일 찾기" → 목록(이름·크기·날짜·열기 링크) 확인 → 남길 파일 선택(선택 안 하면 전부) → "정리하기" → 확인 창 → **지우기 직전에 다시 검사**해서 아직도 고아인 것만 삭제(그 사이 곡에 연결된 파일은 건너뜀).
- 삭제 방식: Storage는 **영구 삭제**(휴지통 없음), Drive는 **휴지통으로 이동**(30일 내 복구). 다른 폴더(콘티 결과물, 찬송가, 교독문, 예배순서)는 절대 건드리지 않음.
- 안전장치(바꿀 때 유지할 것): 곡 목록은 캐시 대신 매번 새로 읽음 / 곡 목록이 비었으면 중단 / 이미지 주소 형식을 하나도 인식 못 하면 중단 / `PPT_FOLDER_ID`가 없으면 Drive는 검사 안 함 / 1시간 이내에 올린 파일 제외 / Storage는 `songs/images/` 밖 경로 삭제 거부 / Drive 목록은 `nextPageToken`으로 끝까지 페이지네이션.
- 참조로 인정하는 필드: 곡의 `image_url`, `keys.*.image_url`(Storage 공개 URL 또는 Firebase 다운로드 URL), `ppt_drive_file_id`, `ppt_drive_url`. 곡 문서에 파일을 가리키는 새 필드를 추가하면 `collect_references`에 반드시 추가할 것(안 그러면 그 파일이 고아로 오인되어 지워짐).
- 검증 방법: 가짜 bucket/Drive로 로직 단위 시험 + AppTest로 화면 + Playwright로 확인 창·실제 삭제 기록까지 확인함(실제 Firebase/Drive로는 확인 못 함).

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
- `apps_script/service_order_assembler.gs` — **배포 완료**(2026-11-29, 사용자가 새 Apps Script 프로젝트로 웹 앱 배포). 배포 URL은 공개 저장소라 여기에 적지 않고 `SERVICE_APPS_SCRIPT_URL` 환경변수에만 둔다. 코드를 고치면 "새 버전"으로 다시 배포해야 반영됨(URL은 유지).
- `data/responsive_readings.json` — dongtanms.kr에서 파싱한 교독문 137개 전체 텍스트(선창/후창 구분). 번호별 PPT 재생성 필요시 이 데이터가 원본.

### 지금까지 준비 완료된 것 (Google Drive, 사용자 계정)
- **교독문 폴더**: `1Hx_Nu9PcocanamlH5U4l6FBBx8eRyh-r` — 136개 전부 업로드 완료 (1~137번, 49번은 원본 자료 자체에 없음), 전부 네이티브 Google Slides 형식, "(아멘)" 마무리 반영됨.
- **찬송가 폴더(현재 사용할 것)**: `찬송가_16x9` = `1U2zfNLnQsVvluuvTIAViY4ULf3vFm9Vy` — 1~645장 전부, 파일명은 번호만(`304` 등), 전부 네이티브 Google Slides, 슬라이드 16:9. 2026-11-29에 새로 만든 폴더이고 **`HYMN_FOLDER_ID`를 이 값으로 바꿔야 함**(아래 "찬송가 16:9 변환 기록" 참고).
- **찬송가 폴더(구, 백업)**: `1Cboh4zAbFn2_F0xWMYsq2J-sHg31SDs-` — yeram.org "PPT 16:9 (깔끔이, 배경O)" 스크래핑 버전 645장. 지우지 말고 백업으로 둘 것(환경변수를 이 값으로 되돌리면 이전 상태로 복귀).
- **예배순서 결과물 저장 폴더**: `1GrPsKCCzNMZdiwti9Awc16o7XEkwUHin` (새로 생성, 비어있음)

### 남은 작업 (사용자 본인이 해야 함 — Claude가 대신 못 하는 부분)
상태 기준일: 2026-11-29.
1. ~~새 Apps Script 프로젝트 배포~~ — **완료**.
2. **환경변수 4개** (Cloud Run/App Hosting 배포 설정):
   - `HYMN_FOLDER_ID=1U2zfNLnQsVvluuvTIAViY4ULf3vFm9Vy` — **새 값으로 변경 완료**(2026-11-30 사용자 확인). 재배포가 반영됐는지는 앱에서 찬송가 번호 검색으로 확인할 것.
   - `READING_FOLDER_ID=1Hx_Nu9PcocanamlH5U4l6FBBx8eRyh-r` (등록 완료)
   - `SERVICE_FOLDER_ID=1GrPsKCCzNMZdiwti9Awc16o7XEkwUHin` (등록 완료)
   - `SERVICE_APPS_SCRIPT_URL=` (등록 완료, 값은 비공개)
3. **최초 기준 템플릿 등록 — 아직 안 함(다음 단계, 사용자가 실제 85장 PPT를 업로드해야 함)**: 앱의 "예배순서 만들기" 페이지에서, 실제 85장짜리 주일예배 PPT 파일을 업로드 → 자동으로 `DEFAULT_SECTION_RANGES` 기준 텍스트 셰이프 감지 → Firestore `service_templates`에 최초 문서 저장. 이걸 해야 이후 매주 생성이 가능해짐. 환경변수 재배포 후에 진행.
4. 첫 실제 생성 결과 확인: 찬송가는 1곡이 여러 슬라이드(보통 2~16장)라서 기존 85장 덱의 찬송가 구간(hymn1 2장 / hymn2 6장 / hymn3 8장)과 개수가 다를 수 있음 — `compute_updated_ranges`가 흡수하는지, 결과 덱 모양이 괜찮은지 한 번 보고 확인.

### 찬송가 16:9 변환 기록 (2026-11-29, 재작업이 필요할 때 읽을 것)
**배경**: 사용자가 공유받은 폴더 "21세기 새찬송가ppt(배경없음)"(`1vml2DuBNUQL8UrT4guMT0tC3RaKUnAOB`, 옛 `.ppt` 658개, 약 540MB)의 파일을 전부 16:9로 바꾸고 악보 이미지를 가로 기준으로 꽉 채워 달라고 요청 → 결과가 `찬송가_16x9` 폴더.

**결과 요약**
- 1~645번 전부 존재, 이름 중복 없음, 전부 Google Slides, 슬라이드 크기 12192000x6858000 EMU(16:9).
- **596~645번 50곡은 변환 안 됨**: 원본이 8KB 이하(깨진/빈 OLE 파일)이거나 599·596처럼 LibreOffice가 못 엶. 이 50곡은 **구 폴더의 파일을 그대로 복사**해 넣음(= 이전 yeram.org 버전, 재변환 아님). 원본 폴더에 정상 파일이 생기면 그 번호만 같은 방식으로 다시 변환해 교체하면 됨.
  - **수기 변경용 메모(사용자 Drive 스프레드시트)**: "찬송가 16:9 변환 실패 곡 메모 (596~645번, 50곡)" — `https://docs.google.com/spreadsheets/d/1Bpdlju7zPvX9p51vTYfzuBMuL8EapzR0t58KX4ZS1iY/edit`. 번호·원본 파일명·크기·실패 원인·원본/현재 파일 링크와 "수기 변경 완료" 칸이 있음. 사용자가 이 목록을 보며 직접 고칠 예정이니 진행 상황은 그 시트의 완료 칸을 참고할 것. (원인: 48곡은 8KB 이하 빈 파일, 599번은 16KB 거의 빈 파일, 596번은 448KB로 정상 크기인데 LibreOffice가 못 열고 PowerPoint에서는 열릴 수 있음.)
  - 현재 새 폴더의 이 50곡은 구 폴더(yeram.org) 복사본인데, 샘플 600·645번은 이미 16:9(9144000x5143500)이고 악보 그림이 슬라이드 전체를 채움. 나머지 48곡은 열어 보지 않아 미확인이므로, 수기 작업 전에 먼저 눈으로 확인하면 불필요한 작업을 줄일 수 있음.
- **1~140번대 139곡은 악보 그림이 4:3 비율**. 가로를 꽉 채우면 아래 가사가 25% 잘리므로, 사용자가 "가로로 늘려서 꽉 채우기"(비율 왜곡 허용)를 선택 → 그림을 슬라이드 전체(16:9)에 늘림. 글자가 옆으로 약간 넓게 보임. 나머지 곡은 그림이 이미 ~1.8:1이라 가로 100%, 세로 ~99%로 왜곡 없이 꽉 참. 되돌리려면(비율 유지) 4:3 그림을 높이 기준으로 맞추고 가운데 정렬하면 되는데 좌우 여백이 남음.
- 원본 폴더에 번호가 겹치는 파일처럼 보인 13곡(172, 175, 176, 178~180, 183~189)은 **같은 파일이 Drive 검색 페이지 경계에서 두 번 나온 것**(id 동일)이라 실제 중복이 아님.

**변환 방법(스크립트는 세션 임시 폴더에 있어 저장소에는 없음 — 필요하면 아래대로 다시 작성)**
1. `download_file_content`(Drive 커넥터)로 `.ppt`를 로컬 파일로 받음(바이너리는 도구 결과 파일로 저장됨).
2. `soffice --headless -env:UserInstallation=file://<고유 임시 프로필> --convert-to pptx` 로 `.pptx` 변환(프로필 디렉터리를 호출마다 따로 쓸 것, 가끔 일시 오류가 나니 1회 재시도).
3. `python-pptx`로: 슬라이드 크기를 12192000x6858000으로 설정, 원본이 4:3이면 나머지 도형을 가로로 (신규폭-원본폭)/2 만큼 이동, 슬라이드에서 가장 큰 그림(악보 이미지)을 가로 12192000에 맞춰 키우고 세로 가운데 정렬, 높이가 슬라이드를 넘는 경우(4:3 그림)만 전체(0,0,12192000,6858000)로 늘림, 그 그림을 맨 뒤로 보내 "1 2 3" 아이콘이 위에 오게 함.
4. `create_file`(Drive 커넥터)에 `base64Content`를 `sha256:<해시>:<절대경로>` 형식의 **파일 참조**로 넘겨 올림(base64를 직접 타이핑하지 말 것). `contentMimeType`을 pptx로 주면 자동으로 Google Slides로 변환됨. 제목은 번호만.
5. 원본이 읽기 전용(소유자 다른 계정에서 공유됨)이라 덮어쓰기는 불가 → 항상 새 파일 생성. 내용 교체가 필요하면 새로 올린 뒤 이전 파일을 `trash_file`로 휴지통에 보낼 것(영구 삭제 아님).

**운영 중 겪은 함정 (다음 작업자 주의)**
- 대량 작업은 서브에이전트에 나눠 맡겼는데(8~5개 병렬), **에이전트가 파일 ID를 잘못 옮겨 적어 "Entity not found"** 나는 일이 반복됨 → 슬라이스 JSON에서 ID를 그대로 복사하게 지시하고, 실패하면 재시도하게 할 것. 에이전트의 "overflow 0" 같은 요약 수치를 믿지 말고 결과 파일을 직접 집계할 것(한 번 이 때문에 4:3 파일 139개를 놓칠 뻔함).
- 에이전트마다 Drive 도구 호출이 곡마다 권한 확인을 띄워 멈춤 → 앱에서 권한 모드를 바꿔야 풀림. 이 클라우드 세션에서는 `/permissions`가 패널을 열지 않음. 저장소 `.claude/settings.json`에는 `mcp__Google_Drive__download_file_content`만 허용 규칙으로 넣어 둠(쓰기 도구인 `create_file`/`trash_file`은 의도적으로 제외).
- 로컬 임시 파일 이름이 겹치면(예: 시험용 `22.ppt`와 에이전트의 `22.ppt`) 서로 지워 "변환 실패"처럼 보임 → 파일명을 작업별로 구분할 것.
- Drive 검색(`search_files`)은 결과가 커서 도구 출력 한도를 넘으면 파일로 저장됨 → `python3 -I`로 그 JSON을 파싱. 페이지 경계에서 같은 id가 두 번 나올 수 있으니 항상 id로 중복 제거.
- `find_file_by_number`(Drive `files.list`)는 `pageSize`를 안 주면 **한 번에 100개만** 돌려줌. 찬송가 645개/교독문 136개 폴더에서 번호 뒤쪽 파일을 못 찾는 버그였고, `nextPageToken`으로 끝까지 넘기도록 고침(2026-11-30). 폴더 목록을 가져오는 코드를 새로 쓸 땐 항상 페이지네이션할 것.
- 푸시: 이 저장소는 Claude GitHub App이 설치돼 있어야 푸시됨(커넥터 재연결만으로는 부족했음). 설치 후엔 새 세션 없이도 푸시가 통과함.

### 설계상 알아야 할 것
- 원본 85장 덱 섹션 인덱스(0-based, `DEFAULT_SECTION_RANGES`): hymn1(4,2) / reading(7,5) / hymn2(19,6) / scripture1(27,7) / special(35,10) / scripture2(46,16) / hymn3(63,8). 말씀은 scripture1+scripture2 두 구간으로 나뉘어 있음(헌금 섹션이 그 사이에 끼어있기 때문).
- 교독문 출처: dongtanms.kr의 "21세기 새찬송가 교독문(개역개정판)" 게시물 — 번호 체계가 교회 PPT의 번호와 정확히 일치함 확인됨.
- 찬송가 출처(현재 `찬송가_16x9`): 대부분(1~595번)은 사용자가 공유한 "21세기 새찬송가ppt(배경없음)" 옛 .ppt를 16:9로 변환한 것이고, 596~645번만 아래 yeram.org 버전(구 폴더)을 복사한 것. 구 폴더의 출처는 이렇다 — yeram.org `/hymn/118{번호:03d}` 게시물(번호 1~645, 118000+번호로 선형 대응) — 로그인 없이 다운로드 가능, PPT 옵션 3종 중 "PPT 16:9 다운로드 (깔끔이, 배경O)" 사용.
