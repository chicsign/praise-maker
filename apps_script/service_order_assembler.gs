// 예배순서 자동화 전용 Apps Script.
// 기존에 쓰고 있는 "가사 PPT 병합" Apps Script(APPS_SCRIPT_URL)는 건드리지 않고,
// 완전히 새로운 Apps Script 프로젝트를 만들어 이 코드를 붙여넣은 뒤 웹 앱으로 배포하세요.
// (배포 시 "실행: 나", "액세스 권한: 모든 사용자"로 설정)
// 배포 후 나온 웹 앱 URL을 praise-maker의 SERVICE_APPS_SCRIPT_URL 환경변수에 넣어주면 됩니다.

function doPost(e) {
  try {
    var body = JSON.parse(e.postData.contents);
    if (body.action === 'assemble_service_order') {
      var result = assembleServiceOrder(body);
      return ContentService.createTextOutput(JSON.stringify(result))
        .setMimeType(ContentService.MimeType.JSON);
    }
    return ContentService.createTextOutput(JSON.stringify({ success: false, error: 'unknown action' }))
      .setMimeType(ContentService.MimeType.JSON);
  } catch (err) {
    return ContentService.createTextOutput(JSON.stringify({ success: false, error: String(err) }))
      .setMimeType(ContentService.MimeType.JSON);
  }
}

function assembleServiceOrder(body) {
  var targetId = body.target_presentation_id;
  var operations = body.operations || [];

  // 아래쪽(인덱스가 큰) 구간부터 처리해야, 아직 처리하지 않은 위쪽 구간의 인덱스가 밀리지 않습니다.
  var sorted = operations.slice().sort(function (a, b) {
    return b.delete_start - a.delete_start;
  });

  var target = SlidesApp.openById(targetId);
  var insertedCounts = {};

  sorted.forEach(function (op) {
    for (var i = 0; i < op.delete_count; i++) {
      target.getSlides()[op.delete_start].remove();
    }

    var source = SlidesApp.openById(op.source_presentation_id);
    var sourceSlides = source.getSlides();
    var indices = op.source_slide_indices;
    var toInsert = indices ? indices.map(function (idx) { return sourceSlides[idx]; }) : sourceSlides;

    toInsert.forEach(function (slide, i) {
      target.insertSlide(op.delete_start + i, slide);
    });

    insertedCounts[op.key] = toInsert.length;
  });

  return { success: true, inserted_counts: insertedCounts };
}
