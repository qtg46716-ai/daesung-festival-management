import hashlib, hmac, io, re
import cv2
import numpy as np
import requests
import streamlit as st
from PIL import Image

st.set_page_config(page_title="학교축제 출석확인", page_icon="📷", layout="centered")

def api(action, **payload):
    r = requests.post(st.secrets["APPS_SCRIPT_URL"], json={
        "action": action, "key": st.secrets["APP_SHARED_KEY"], **payload
    }, timeout=35)
    r.raise_for_status()
    return r.json()

# Streamlit Secrets에 ADMIN_PASSWORD를 별도로 설정합니다.
if not st.session_state.get("authenticated", False):
    st.title("🔐 출석확인 관리자 로그인")
    with st.form("admin_login"):
        password = st.text_input("관리자 비밀번호", type="password")
        login = st.form_submit_button("로그인", type="primary")
    if login:
        expected = str(st.secrets.get("ADMIN_PASSWORD", ""))
        if expected and hmac.compare_digest(password, expected):
            st.session_state.authenticated = True
            st.rerun()
        st.error("비밀번호가 올바르지 않습니다.")
    st.stop()

st.title("📷 학교축제 출석확인 관리자")
if st.sidebar.button("로그아웃"):
    st.session_state.clear(); st.rerun()

st.session_state.setdefault("scan_generation", 0)
st.session_state.setdefault("last_fingerprint", None)
st.session_state.setdefault("last_result", None)

def next_scan():
    st.session_state.scan_generation += 1
    st.session_state.last_fingerprint = None
    st.session_state.last_result = None

tab_scan, tab_stats = st.tabs(["QR 자동 입장 확인", "방문자 통계 및 CSV"])
with tab_scan:
    st.info("QR코드를 촬영하거나 이미지로 입력하면 별도의 입장 버튼 없이 자동 처리합니다.")
    mode = st.radio("QR 입력 방식", ["카메라 촬영", "이미지 파일", "USB QR 인식기"], horizontal=True)
    generation = st.session_state.scan_generation
    raw = None
    typed_token = ""
    if mode == "카메라 촬영":
        upload = st.camera_input("방문자의 QR코드를 촬영하세요", key=f"camera_{generation}")
        if upload is not None: raw = upload.getvalue()
    elif mode == "이미지 파일":
        upload = st.file_uploader("QR코드 이미지 선택", type=["png", "jpg", "jpeg"], key=f"file_{generation}")
        if upload is not None: raw = upload.getvalue()
    else:
        typed_token = st.text_input("USB QR 인식기 입력란 (스캔 후 Enter)", key=f"usb_{generation}").strip()

    fingerprint = hashlib.sha256(raw).hexdigest() if raw else ("token:" + typed_token if typed_token else None)
    if fingerprint and fingerprint != st.session_state.last_fingerprint:
        st.session_state.last_fingerprint = fingerprint
        token = typed_token
        try:
            if raw:
                image = Image.open(io.BytesIO(raw)).convert("RGB")
                bgr = cv2.cvtColor(np.array(image), cv2.COLOR_RGB2BGR)
                token, points, _ = cv2.QRCodeDetector().detectAndDecode(bgr)
                token = (token or "").strip()
            if not re.fullmatch(r"[0-9a-fA-F]{32}", token or ""):
                st.session_state.last_result = {"ok":False, "message":"유효한 축제 QR코드를 인식하지 못했습니다."}
            else:
                with st.spinner("사전 등록 여부 확인 및 입장 처리 중..."):
                    st.session_state.last_result = api("checkin", token=token)
        except Exception as e:
            st.session_state.last_result = {"ok":False, "message":f"통신 또는 처리 오류: {e}. 구글시트에서 상태를 확인한 뒤 재시도하세요."}

    result = st.session_state.last_result
    if result:
        if result.get("ok"):
            v = result.get("visitor", {})
            st.success(f"입장 확인 완료: {v.get('name','')}님")
            st.write(f"학교: {v.get('school','')}")
            st.write(f"방문 목적: {v.get('purpose','')}")
            st.write("등록완료: 완료")
            st.write(f"입장일시: {v.get('checkin_time','')}")
        else:
            st.error(result.get("message", "입장 처리에 실패했습니다."))
        st.button("다음 방문자 확인", on_click=next_scan, type="primary")

with tab_stats:
    if st.button("통계 새로고침"):
        try: st.session_state.stats = api("stats")
        except Exception as e: st.session_state.stats = {"ok":False,"message":str(e)}
    stats = st.session_state.get("stats")
    if stats:
        if stats.get("ok"):
            c1,c2,c3 = st.columns(3)
            c1.metric("사전 등록자", stats["total"])
            c2.metric("입장 완료", stats["checked_in"])
            c3.metric("미입장", stats["not_checked_in"])
            st.dataframe(stats["by_purpose"], use_container_width=True, hide_index=True)
            try:
                export = api("export")
                if export.get("ok"):
                    import csv
                    output = io.StringIO(newline="")
                    writer = csv.writer(output)
                    writer.writerow(export["headers"])
                    writer.writerows(export["rows"])
                    st.download_button("방문자 전체 명단 CSV 다운로드", output.getvalue().encode("utf-8-sig"),
                        "학교축제외부방문자.csv", "text/csv")
            except Exception as e:
                st.warning(f"CSV 다운로드 자료를 가져오지 못했습니다: {e}")
        else: st.error(stats.get("message", "통계 조회 실패"))
