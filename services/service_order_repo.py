import datetime

import streamlit as st

from services.firebase_service import db

CACHE_TTL_SECONDS = 300  # 5분: 캐시된 값이 최대 이만큼 오래될 수 있음


@st.cache_data(ttl=CACHE_TTL_SECONDS, show_spinner=False)
def fetch_latest_service_template():
    docs = list(
        db.collection("service_templates")
        .order_by("created_at", direction="DESCENDING")
        .limit(1)
        .stream()
    )
    if not docs:
        return None
    doc = docs[0]
    return (doc.id, doc.to_dict())


def save_service_template(file_id, title, view_link, section_ranges, text_shape_ids, user_email):
    db.collection("service_templates").add({
        "file_id": file_id,
        "title": title,
        "view_link": view_link,
        "section_ranges": section_ranges,
        "text_shape_ids": text_shape_ids,
        "user_email": user_email,
        "created_at": datetime.datetime.now()
    })
    fetch_latest_service_template.clear()
