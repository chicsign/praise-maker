"""곡(Firestore)과 연결되지 않은 '고아 파일'을 찾아 정리하는 도구.

- Firebase Storage `songs/images/` : 곡의 악보 이미지. 곡을 삭제하거나 악보를 교체해도 파일은 남음.
- Google Drive `PPT_FOLDER_ID` 폴더 : 곡의 공통 가사 PPT. 곡을 삭제하거나 PPT를 교체해도 파일은 남음.

다른 폴더(콘티 결과물, 찬송가, 교독문, 예배순서)는 절대 건드리지 않습니다.
삭제는 Storage는 영구 삭제(휴지통 없음), Drive는 휴지통으로 이동(복구 가능)입니다.
"""
import datetime
import re
from urllib.parse import unquote

STORAGE_PREFIX = "songs/images/"
GRACE_PERIOD = datetime.timedelta(hours=1)   # 방금 올린 파일은 아직 곡 문서에 저장되기 전일 수 있어 제외
FOLDER_MIME = "application/vnd.google-apps.folder"

_DRIVE_ID_RE = re.compile(r"/d/([A-Za-z0-9_-]+)|[?&]id=([A-Za-z0-9_-]+)")


def drive_id_from_url(url):
    if not url:
        return None
    m = _DRIVE_ID_RE.search(url)
    return (m.group(1) or m.group(2)) if m else None


def blob_name_from_url(url):
    """공개 URL(https://storage.googleapis.com/<bucket>/songs/images/x.jpg) 또는
    Firebase 다운로드 URL(.../o/songs%2Fimages%2Fx.jpg?alt=media)에서 Storage 객체 이름을 뽑습니다."""
    if not url:
        return None
    decoded = unquote(url.split("?")[0])
    i = decoded.find(STORAGE_PREFIX)
    return decoded[i:] if i >= 0 else None


def collect_references(songs):
    """곡들이 참조 중인 (Storage 객체 이름 집합, Drive 파일 ID 집합)과, 인식하지 못한 이미지 주소 개수."""
    blob_names, drive_ids, unrecognized = set(), set(), 0
    for s in songs:
        urls = [s.get("image_url")] + [(k or {}).get("image_url") for k in (s.get("keys") or {}).values()]
        for u in urls:
            if not u:
                continue
            name = blob_name_from_url(u)
            if name:
                blob_names.add(name)
            else:
                unrecognized += 1
        for v in (s.get("ppt_drive_file_id"), drive_id_from_url(s.get("ppt_drive_url"))):
            if v:
                drive_ids.add(v)
    return blob_names, drive_ids, unrecognized


def _parse_time(value):
    if not value:
        return None
    if isinstance(value, datetime.datetime):
        return value if value.tzinfo else value.replace(tzinfo=datetime.timezone.utc)
    try:
        return datetime.datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None


def _is_recent(created, now):
    return created is not None and (now - created) < GRACE_PERIOD


def find_orphan_blobs(bucket, referenced, now):
    out = []
    for b in bucket.list_blobs(prefix=STORAGE_PREFIX):
        if b.name.endswith("/") or b.name in referenced:
            continue
        created = _parse_time(getattr(b, "time_created", None))
        if _is_recent(created, now):
            continue
        out.append({
            "id": b.name, "name": b.name[len(STORAGE_PREFIX):],
            "size": int(getattr(b, "size", 0) or 0), "created": created,
            "link": f"https://storage.googleapis.com/{bucket.name}/{b.name}",
        })
    return out


def find_orphan_drive_files(drive_service, folder_id, referenced_ids, now):
    out, page_token = [], None
    while True:   # files.list는 기본 100개씩만 주므로 끝까지 넘겨야 함
        resp = drive_service.files().list(
            q=f"'{folder_id}' in parents and trashed=false and mimeType != '{FOLDER_MIME}'",
            fields="nextPageToken, files(id, name, size, createdTime, webViewLink)",
            pageSize=1000, pageToken=page_token,
            supportsAllDrives=True, includeItemsFromAllDrives=True,
        ).execute()
        for f in resp.get("files", []):
            if f["id"] in referenced_ids:
                continue
            created = _parse_time(f.get("createdTime"))
            if _is_recent(created, now):
                continue
            out.append({
                "id": f["id"], "name": f["name"], "size": int(f.get("size") or 0),
                "created": created, "link": f.get("webViewLink", ""),
            })
        page_token = resp.get("nextPageToken")
        if not page_token:
            return out


def scan(bucket, drive_service, ppt_folder_id, songs, now=None):
    """고아 파일 후보를 찾습니다. 판단 근거가 불확실하면 지우는 쪽으로 가지 않고 예외를 냅니다."""
    now = now or datetime.datetime.now(datetime.timezone.utc)
    if not songs:
        raise ValueError("곡 목록을 불러오지 못했거나 비어 있어서 중단했어요. (이 상태로 찾으면 모든 파일이 연동 안 된 것으로 보입니다)")
    blob_refs, drive_refs, unrecognized = collect_references(songs)
    if unrecognized and not blob_refs:
        raise ValueError("악보 이미지 주소 형식을 하나도 인식하지 못해서 중단했어요. 개발자에게 알려 주세요.")

    storage = find_orphan_blobs(bucket, blob_refs, now)
    folder_ok = bool(ppt_folder_id) and ppt_folder_id != "FOLDER_ID"
    drive = find_orphan_drive_files(drive_service, ppt_folder_id, drive_refs, now) if folder_ok else None
    return {"storage": storage, "drive": drive, "song_count": len(songs), "scanned_at": now}


def delete_storage_objects(bucket, names):
    ok, errors = 0, []
    for n in names:
        if not n.startswith(STORAGE_PREFIX):          # 안전장치: 악보 이미지 폴더 밖은 절대 지우지 않음
            errors.append((n, "허용되지 않은 경로"))
            continue
        try:
            bucket.blob(n).delete()
            ok += 1
        except Exception as e:
            errors.append((n, str(e)))
    return ok, errors


def trash_drive_files(drive_service, ids):
    ok, errors = 0, []
    for i in ids:
        try:
            drive_service.files().update(fileId=i, body={"trashed": True}, supportsAllDrives=True).execute()
            ok += 1
        except Exception as e:
            errors.append((i, str(e)))
    return ok, errors


def cleanup(bucket, drive_service, ppt_folder_id, songs, storage_ids, drive_ids, now=None):
    """사용자가 목록을 확인한 뒤 실제로 지우는 단계.

    목록을 본 사이에 곡이 새로 저장되어 파일이 다시 연결됐을 수 있으므로, 지우기 직전에 다시 검사해서
    '지금도 여전히 고아인 것'만 지웁니다 (그 사이 연결된 파일은 건너뛰고 skipped로 셉니다)."""
    result = scan(bucket, drive_service, ppt_folder_id, songs, now)
    storage_set, drive_set = set(storage_ids), set(drive_ids)
    still_storage = [o["id"] for o in result["storage"] if o["id"] in storage_set]
    still_drive = [o["id"] for o in (result["drive"] or []) if o["id"] in drive_set]
    ok_s, err_s = delete_storage_objects(bucket, still_storage)
    ok_d, err_d = trash_drive_files(drive_service, still_drive)
    return {
        "storage_ok": ok_s, "drive_ok": ok_d, "errors": err_s + err_d,
        "skipped": (len(storage_set) - len(still_storage)) + (len(drive_set) - len(still_drive)),
    }
