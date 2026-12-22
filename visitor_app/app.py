import io, uuid
import qrcode
import requests
import streamlit as st

st.set_page_config(page_title="학교축제 방문자 사전등록", page_icon="🎪", layout="centered")

def api(action, **payload):
    r = requests.post(st.secrets["APPS_SCRIPT_URL"], json={
        "action": action, "key": st.secrets["APP_SHARED_KEY"], **payload
    }, timeout=30)
    r.raise_for_status()
    data = r.json()
    if not data.get("ok"):
        raise RuntimeError(data.get("message", "요청을 처리하지 못했습니다."))
    return data

st.title("🎪 학교축제 방문자 사전등록")
st.write("방문 정보를 등록하면 입장용 QR코드가 자동으로 발급됩니다.")
st.info("발급된 QR코드는 본인 입장 확인에 사용됩니다. 타인과 공유하지 마세요.")

with st.form("visitor_registration"):
    school = st.text_input("학교 *")
    student_id = st.text_input("학번", help="외부 방문자는 비워 두셔도 됩니다.")
    name = st.text_input("이름 *")
    phone = st.text_input("연락처 *", placeholder="010-1234-5678")
    purpose = st.selectbox("방문 목적 *", ["축제 관람", "학생·교직원 가족", "학교 관계자", "초청 및 업무", "공연", "기타"])
    consent = st.checkbox("개인정보 수집·이용 안내를 확인하고 동의합니다. *")
    submit = st.form_submit_button("방문자 등록하기", type="primary", use_container_width=True)

if submit:
    if not all(x.strip() for x in [school, name, phone]):
        st.error("학교, 이름, 연락처를 입력해 주세요.")
    elif not consent:
        st.error("개인정보 수집·이용 동의가 필요합니다.")
    else:
        token = uuid.uuid4().hex
        try:
            api("register", visitor={"school":school.strip(), "student_id":student_id.strip(),
                "name":name.strip(), "phone":phone.strip(), "purpose":purpose, "token":token})
            st.session_state.registered = {"school":school.strip(), "name":name.strip(), "purpose":purpose, "token":token}
            st.success("사전 등록이 완료되었습니다.")
        except Exception as e:
            st.error(f"등록 중 오류가 발생했습니다: {e}")

if st.session_state.get("registered"):
    v = st.session_state.registered
    st.divider()
    st.subheader("입장용 QR코드")
    st.write(f"**이름:** {v['name']}  \n**학교:** {v['school']}  \n**방문 목적:** {v['purpose']}")
    image = qrcode.make(v["token"])
    buf = io.BytesIO(); image.save(buf, format="PNG"); png = buf.getvalue()
    st.image(png, width=280, caption="축제 당일 관리자에게 제시해 주세요.")
    st.download_button("QR코드 이미지 저장", png, "학교축제_입장_QR.png", "image/png", use_container_width=True)
    st.caption("QR코드에는 이름이나 연락처가 아닌 무작위 식별 토큰만 포함됩니다.")
