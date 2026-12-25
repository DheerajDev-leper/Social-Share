import streamlit as st
import requests
import base64
import urllib.parse
import html
import os

# ----------------------------------------------------------------------------
# Config
# ----------------------------------------------------------------------------
API_BASE_URL = os.getenv("API_BASE_URL", "http://localhost:8000").rstrip("/")
REQUEST_TIMEOUT = 10  # seconds

st.set_page_config(page_title="Simple Social", page_icon="🚀", layout="wide")

# ----------------------------------------------------------------------------
# Global styling — makes cards/grid feel more like a real app and keeps things
# readable on both wide desktop screens and narrow mobile viewports.
# ----------------------------------------------------------------------------
st.markdown(
    """
    <style>
        .block-container {padding-top: 2rem; max-width: 1100px;}
        .post-card {
            border: 1px solid rgba(49, 51, 63, 0.15);
            border-radius: 12px;
            padding: 1rem 1rem 0.5rem 1rem;
            margin-bottom: 1.25rem;
            background-color: rgba(255, 255, 255, 0.02);
        }
        .post-header {display:flex; align-items:center; gap:0.6rem; margin-bottom:0.5rem;}
        .avatar {
            width: 34px; height: 34px; border-radius: 50%;
            background: linear-gradient(135deg,#7c5cff,#5ac8fa);
            color: white; display:flex; align-items:center; justify-content:center;
            font-weight: 600; font-size: 0.95rem; flex-shrink:0;
        }
        .post-meta {display:flex; flex-direction:column; line-height:1.1;}
        .post-email {font-weight:600; font-size:0.95rem;}
        .post-date {font-size:0.75rem; opacity:0.6;}
        .empty-state {text-align:center; padding:3rem 1rem; opacity:0.7;}
    </style>
    """,
    unsafe_allow_html=True,
)

# ----------------------------------------------------------------------------
# Session state
# ----------------------------------------------------------------------------
if "token" not in st.session_state:
    st.session_state.token = None
if "user" not in st.session_state:
    st.session_state.user = None
if "confirm_delete_id" not in st.session_state:
    st.session_state.confirm_delete_id = None


def get_headers():
    """Get authorization headers with token"""
    if st.session_state.token:
        return {"Authorization": f"Bearer {st.session_state.token}"}
    return {}


def api_request(method, path, **kwargs):
    """Thin wrapper around requests that centralizes error handling so every
    page doesn't need its own try/except for connection issues."""
    try:
        response = requests.request(
            method, f"{API_BASE_URL}{path}", timeout=REQUEST_TIMEOUT, **kwargs
        )
        return response, None
    except requests.exceptions.ConnectionError:
        return None, "Can't reach the server. Is the backend running?"
    except requests.exceptions.Timeout:
        return None, "The server took too long to respond. Please try again."
    except requests.exceptions.RequestException as e:
        return None, f"Something went wrong: {e}"


def initials_for(email: str) -> str:
    return (email or "?").strip()[0].upper()


def response_json(response):
    try:
        return response.json()
    except ValueError:
        return None


# ----------------------------------------------------------------------------
# Pages
# ----------------------------------------------------------------------------
def login_page():
    st.title("🚀 Welcome to Social Share!")
    st.caption("Log in or create an account to start sharing.")

    with st.form("auth_form"):
        email = st.text_input("Email")
        password = st.text_input("Password", type="password")
        col1, col2 = st.columns(2)
        login_clicked = col1.form_submit_button("Login", type="primary", use_container_width=True)
        signup_clicked = col2.form_submit_button("Sign Up", use_container_width=True)

    if not email or not password:
        if login_clicked or signup_clicked:
            st.warning("Please enter both an email and a password.")
        return

    if login_clicked:
        with st.spinner("Logging in..."):
            response, err = api_request(
                "POST", "/auth/jwt/login", data={"username": email, "password": password}
            )
        if err:
            st.error(err)
        elif response.status_code == 200:
            payload = response_json(response)
            if not isinstance(payload, dict) or not payload.get("access_token"):
                st.error("Login succeeded but the server returned an invalid response.")
                return
            st.session_state.token = payload["access_token"]
            user_response, user_err = api_request("GET", "/users/me", headers=get_headers())
            if user_err:
                st.error(user_err)
            elif user_response.status_code == 200:
                user = response_json(user_response)
                if not isinstance(user, dict) or not user.get("email"):
                    st.error("Logged in, but the profile response was invalid.")
                    return
                st.session_state.user = user
                st.rerun()
            else:
                st.error("Logged in, but failed to load your profile.")
        else:
            st.error("Invalid email or password.")

    if signup_clicked:
        with st.spinner("Creating your account..."):
            response, err = api_request(
                "POST", "/auth/register", json={"email": email, "password": password}
            )
        if err:
            st.error(err)
        elif response.status_code == 201:
            st.success("Account created! Click Login to continue.")
        else:
            try:
                payload = response_json(response)
                detail = payload.get("detail", "Registration failed") if isinstance(payload, dict) else "Registration failed"
            except (AttributeError, TypeError):
                detail = "Registration failed"
            st.error(f"Registration failed: {detail}")


def upload_page():
    st.title("📸 Share Something")

    uploaded_file = st.file_uploader(
        "Choose media",
        type=["png", "jpg", "jpeg", "mp4", "avi", "mov", "mkv", "webm"],
        help="Images and short videos are both supported.",
    )

    if uploaded_file is not None:
        preview_col, form_col = st.columns([1, 1.4], gap="large")
        with preview_col:
            if uploaded_file.type.startswith("image/"):
                st.image(uploaded_file, use_container_width=True, caption="Preview")
            else:
                st.video(uploaded_file)
        with form_col:
            caption = st.text_area(
                "Caption", placeholder="What's on your mind?", max_chars=280, height=140
            )
            st.caption(f"{len(caption)}/280")
            share_clicked = st.button("Share", type="primary", use_container_width=True)

        if share_clicked:
            with st.spinner("Uploading..."):
                files = {"file": (uploaded_file.name, uploaded_file.getvalue(), uploaded_file.type)}
                data = {"caption": caption}
                response, err = api_request(
                    "POST", "/upload", files=files, data=data, headers=get_headers()
                )
            if err:
                st.error(err)
            elif response.status_code == 200:
                st.success("Posted!")
                st.rerun()
            else:
                st.error(f"Status: {response.status_code}")

                try:
                    st.json(response.json())
                except Exception:
                    st.text(response.text)
    else:
        st.info("Choose an image or video above to get started.")


def encode_text_for_overlay(text):
    """Encode text for ImageKit overlay - base64 then URL encode"""
    if not text:
        return ""
    base64_text = base64.b64encode(text.encode("utf-8")).decode("utf-8")
    return urllib.parse.quote(base64_text)


def create_transformed_url(original_url, transformation_params, caption=None):
    if not original_url:
        return ""

    if "ik.imagekit.io" not in original_url:
        return original_url

    if caption:
        encoded_caption = encode_text_for_overlay(caption)
        transformation_params = (
            f"l-text,ie-{encoded_caption},ly-N20,lx-20,"
            f"fs-100,co-white,bg-000000A0,l-end"
        )

    if not transformation_params:
        return original_url

    parts = original_url.split("/")
    if len(parts) < 5:
        return original_url

    base_url = "/".join(parts[:4])
    file_path = "/".join(parts[4:])

    return f"{base_url}/tr:{transformation_params}/{file_path}"


def render_post(post):
    if not isinstance(post, dict) or not post.get("id") or not post.get("url"):
        st.error("Received an invalid post.")
        return
    if post.get("file_type") not in {"image", "video"}:
        st.error("Received a post with an unsupported media type.")
        return

    with st.container():
        st.markdown('<div class="post-card">', unsafe_allow_html=True)

        header_col, delete_col = st.columns([5, 1])
        with header_col:
            email = str(post.get("email") or "?")
            safe_email = html.escape(email)
            st.markdown(
                f"""
                <div class="post-header">
                    <div class="avatar">{html.escape(initials_for(email))}</div>
                    <div class="post-meta">
                        <span class="post-email">{safe_email}</span>
                        <span class="post-date">{html.escape(str(post.get('created_at', ''))[:10])}</span>
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
        with delete_col:
            if post.get("is_owner", False):
                if st.session_state.confirm_delete_id == post["id"]:
                    c1, c2 = st.columns(2)
                    if c1.button("✅", key=f"confirm_{post['id']}", help="Confirm delete"):
                        response, err = api_request(
                            "DELETE", f"/posts/{post['id']}", headers=get_headers()
                        )
                        if err:
                            st.error(err)
                        elif response.status_code == 200:
                            st.session_state.confirm_delete_id = None
                            st.success("Post deleted!")
                            st.rerun()
                        else:
                            st.error("Failed to delete post.")
                    if c2.button("✖️", key=f"cancel_{post['id']}", help="Cancel"):
                        st.session_state.confirm_delete_id = None
                        st.rerun()
                else:
                    if st.button("🗑️", key=f"delete_{post['id']}", help="Delete post"):
                        st.session_state.confirm_delete_id = post["id"]
                        st.rerun()

        caption = post.get("caption", "")
        if post["file_type"] == "image":
            uniform_url = create_transformed_url(post["url"], "", caption)
            st.image(uniform_url, use_container_width=True)
        else:
            uniform_video_url = create_transformed_url(
                post["url"], "w-400,h-200,cm-pad_resize,bg-blurred"
            )
            st.video(uniform_video_url)
            if caption:
                st.caption(caption)

        st.markdown("</div>", unsafe_allow_html=True)


def feed_page():
    header_col, refresh_col = st.columns([5, 1])
    header_col.title("🏠 Feed")
    if refresh_col.button("🔄 Refresh", use_container_width=True):
        st.rerun()

    with st.spinner("Loading feed..."):
        response, err = api_request("GET", "/feed", headers=get_headers())

    if err:
        st.error(err)
        return
    if response.status_code != 200:
        st.error("Failed to load feed.")
        return

    payload = response_json(response)
    if not isinstance(payload, dict) or not isinstance(payload.get("posts"), list):
        st.error("The server returned an invalid feed response.")
        return
    posts = payload["posts"]

    if not posts:
        st.markdown(
            '<div class="empty-state">📭<br><b>No posts yet.</b><br>'
            "Be the first to share something!</div>",
            unsafe_allow_html=True,
        )
        return

    # Responsive grid: 2 columns on desktop, stacks automatically on mobile.
    columns = st.columns(2, gap="medium")
    for i, post in enumerate(posts):
        with columns[i % 2]:
            render_post(post)


# ----------------------------------------------------------------------------
# Main app logic
# ----------------------------------------------------------------------------
if st.session_state.user is None:
    login_page()
else:
    with st.sidebar:
        st.markdown(
            f"""
            <div style="display:flex;align-items:center;gap:0.6rem;margin-bottom:0.5rem;">
                <div class="avatar">{initials_for(st.session_state.user['email'])}</div>
                <div><b>{st.session_state.user['email']}</b></div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        if st.button("Logout", use_container_width=True):
            st.session_state.user = None
            st.session_state.token = None
            st.rerun()

        st.markdown("---")
        page = st.radio("Navigate:", ["🏠 Feed", "📸 Upload"])

    if page == "🏠 Feed":
        feed_page()
    else:
        upload_page()