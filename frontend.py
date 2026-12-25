import streamlit as st
import requests
import html
import os
import time
from dotenv import load_dotenv
from requests_toolbelt.multipart.encoder import MultipartEncoder, MultipartEncoderMonitor

# ----------------------------------------------------------------------------
# Config
# ----------------------------------------------------------------------------
load_dotenv()

API_BASE_URL = (
    os.getenv("API_BASE_URL", "http://localhost:8000").strip().rstrip("/")
    or "http://localhost:8000"
)
REQUEST_TIMEOUT = 10  # seconds
UPLOAD_TIMEOUT = (10, 600)
MAX_UPLOAD_BYTES = 100 * 1024 * 1024
FEED_PAGE_SIZE = 10
FEED_CACHE_SECONDS = 15

st.set_page_config(page_title="Social Share", page_icon="🚀", layout="wide")

# ----------------------------------------------------------------------------
# Keep styling responsive to Streamlit's active light/dark palette.
# ----------------------------------------------------------------------------
st.markdown(
    """
    <style>
        .stApp {
            background:
                radial-gradient(ellipse at 10% 0%, rgba(124,92,255,.13), transparent 32%),
                radial-gradient(ellipse at 95% 8%, rgba(90,200,250,.09), transparent 25%);
        }
        .block-container {padding: 3.5rem 1.5rem 4rem; max-width: 1080px;}
        h1, h2, h3 {letter-spacing: -.035em;}
        h1 {font-weight: 750;}
        [data-testid="stSidebar"] {border-right: 1px solid rgba(128,128,128,.16);}
        [data-testid="stForm"] {
            padding: 0;
        }
        [data-testid="stVerticalBlockBorderWrapper"] {border-radius: 18px;}
        [data-testid="stFileUploaderDropzone"] {
            border-radius: 14px;
            border-style: dashed;
        }
        [data-testid="stTextInput"] input {border-radius: 10px;}
        div.stButton > button, div.stFormSubmitButton > button {
            border-radius: 10px;
            font-weight: 600;
            transition: transform .15s ease, box-shadow .15s ease;
        }
        div.stButton > button:hover, div.stFormSubmitButton > button:hover {
            transform: translateY(-1px);
            box-shadow: 0 5px 16px rgba(124,92,255,.16);
        }
        .post-header {display:flex; align-items:center; gap:0.7rem; margin-bottom:0.65rem;}
        .avatar {
            width: 40px; height: 40px; border-radius: 50%;
            background: linear-gradient(135deg,#7c5cff,#5ac8fa);
            color: white; display:flex; align-items:center; justify-content:center;
            font-weight: 700; font-size: 1rem; flex-shrink:0;
        }
        .post-meta {
            display:flex;
            flex-direction:column;
            line-height:1.1;
            min-width:0;
            overflow-wrap:anywhere;
            word-break:break-word;
        }
        .post-email {
            font-weight:600;
            font-size:0.95rem;
            overflow-wrap:anywhere;
            word-break:break-word;
        }
        .post-date {font-size:0.75rem; opacity:0.6;}
        @media (max-width: 640px) {
            .block-container {padding: 3rem 1rem 3rem;}
        }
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
if "navigation_page" not in st.session_state:
    st.session_state.navigation_page = "🏠 Feed"
if "feed_posts" not in st.session_state:
    st.session_state.feed_posts = []
if "feed_loaded_at" not in st.session_state:
    st.session_state.feed_loaded_at = 0.0
if "feed_has_more" not in st.session_state:
    st.session_state.feed_has_more = False
if st.session_state.pop("navigate_to_feed", False):
    st.session_state.navigation_page = "🏠 Feed"
if st.session_state.pop("clear_upload_on_rerun", False):
    st.session_state.pop("media_upload", None)
flash_message = st.session_state.pop("flash_message", None)


def get_headers():
    """Get authorization headers with token"""
    if st.session_state.token:
        return {"Authorization": f"Bearer {st.session_state.token}"}
    return {}


def clear_authentication():
    st.session_state.token = None
    st.session_state.user = None
    st.session_state.confirm_delete_id = None
    clear_feed_cache()


def clear_feed_cache():
    st.session_state.feed_posts = []
    st.session_state.feed_loaded_at = 0.0
    st.session_state.feed_has_more = False


def api_request(method, path, **kwargs):
    """Thin wrapper around requests that centralizes error handling so every
    page doesn't need its own try/except for connection issues."""
    try:
        response = requests.request(
            method,
            f"{API_BASE_URL}{path}",
            timeout=kwargs.pop("timeout", REQUEST_TIMEOUT),
            **kwargs,
        )
        return response, None
    except requests.exceptions.ConnectionError:
        return None, "Can't reach the server. Is the backend running?"
    except requests.exceptions.Timeout:
        return None, "The server took too long to respond. Please try again."
    except requests.exceptions.RequestException as e:
        return None, f"Something went wrong: {e}"


def initials_for(email: str) -> str:
    return (email or "").strip()[:1].upper() or "?"


def response_json(response):
    try:
        return response.json()
    except ValueError:
        return None


def response_message(response, fallback):
    payload = response_json(response)
    if isinstance(payload, dict) and isinstance(payload.get("detail"), str):
        return payload["detail"]
    return fallback


# ----------------------------------------------------------------------------
# Pages
# ----------------------------------------------------------------------------
def login_page():
    intro_col, form_col = st.columns([1.1, 1], gap="large", vertical_alignment="center")
    with intro_col:
        st.markdown("#### 🚀 SOCIAL SHARE")
        st.title("Make room for good moments.")
        st.write("A simple place to share photos and videos with your community.")
        st.markdown("**Share a moment. Find a little inspiration.**")

    with form_col:
        with st.container(border=True):
            st.subheader("Welcome")
            st.caption("Log in or create your account to continue.")
            with st.form("auth_form"):
                email = st.text_input("Email", placeholder="you@example.com")
                password = st.text_input("Password", type="password")
                col1, col2 = st.columns(2)
                login_clicked = col1.form_submit_button(
                    "Log in", type="primary", use_container_width=True
                )
                signup_clicked = col2.form_submit_button(
                    "Create account", use_container_width=True
                )

    if not email or not password:
        if login_clicked or signup_clicked:
            st.warning("Please enter both an email and a password.")
        return

    if login_clicked:
        with st.spinner("Signing in and loading your profile..."):
            response, err = api_request(
                "POST", "/auth/jwt/login", data={"username": email, "password": password}
            )
            if err:
                st.error(err)
            elif response.status_code != 200:
                st.error("Invalid email or password.")
            else:
                payload = response_json(response)
                if not isinstance(payload, dict) or not payload.get("access_token"):
                    st.error("Login succeeded but the server returned an invalid response.")
                else:
                    token = payload["access_token"]
                    user_response, user_err = api_request(
                        "GET",
                        "/users/me",
                        headers={"Authorization": f"Bearer {token}"},
                    )
                    if user_err:
                        st.error(user_err)
                    elif user_response.status_code != 200:
                        st.error("Signed in, but could not load your profile.")
                    else:
                        user = response_json(user_response)
                        if not isinstance(user, dict) or not user.get("email"):
                            st.error("Signed in, but the profile response was invalid.")
                        else:
                            clear_feed_cache()
                            st.session_state.token = token
                            st.session_state.user = user
                            st.rerun()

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
    st.title("Create a post")
    st.caption("Share a photo or video with your community.")

    with st.container(border=True):
        uploaded_file = st.file_uploader(
            "Choose a photo or video",
            type=["png", "jpg", "jpeg", "webp", "mp4", "avi", "mov", "mkv", "webm"],
            help="Maximum file size: 100 MiB.",
            key="media_upload",
        )

    if uploaded_file is not None:
        if uploaded_file.size > MAX_UPLOAD_BYTES:
            st.error("This file is larger than the 100 MiB limit. Choose a smaller file.")
            return

        st.caption(
            f"{uploaded_file.name} · {uploaded_file.size / (1024 * 1024):.1f} MiB"
        )
        preview_col, form_col = st.columns([1, 1.1], gap="large")
        with preview_col:
            with st.container(border=True):
                if uploaded_file.type.startswith("image/"):
                    st.image(uploaded_file, use_container_width=True, caption="Preview")
                else:
                    st.video(uploaded_file)
        with form_col:
            with st.container(border=True):
                st.subheader("Add a caption")
                caption = st.text_area(
                    "Caption",
                    placeholder="What's on your mind?",
                    max_chars=280,
                    height=140,
                    label_visibility="collapsed",
                )
                st.caption(f"{len(caption)} / 280 characters")
                share_clicked = st.button(
                    "Share post", type="primary", use_container_width=True
                )

        if share_clicked:
            uploaded_file.seek(0)
            encoder = MultipartEncoder(
                fields={
                    "file": (
                        uploaded_file.name,
                        uploaded_file,
                        uploaded_file.type or "application/octet-stream",
                    ),
                    "caption": caption,
                }
            )
            progress = st.progress(0, text="Preparing upload...")
            last_percent = -1

            def update_progress(monitor):
                nonlocal last_percent
                percent = min(100, int(monitor.bytes_read * 100 / monitor.len))
                if percent == 100 or percent >= last_percent + 2:
                    progress.progress(percent, text=f"Uploading media... {percent}%")
                    last_percent = percent

            monitor = MultipartEncoderMonitor(encoder, update_progress)
            upload_headers = {
                **get_headers(),
                "Content-Type": monitor.content_type,
            }
            try:
                response, err = api_request(
                    "POST",
                    "/upload",
                    data=monitor,
                    headers=upload_headers,
                    timeout=UPLOAD_TIMEOUT,
                )
            finally:
                progress.empty()

            if err:
                st.error(err)
            elif response.status_code == 200:
                clear_feed_cache()
                st.session_state.flash_message = "Your post was shared."
                st.session_state.navigate_to_feed = True
                st.session_state.clear_upload_on_rerun = True
                st.rerun()
            elif response.status_code == 401:
                clear_authentication()
                st.warning("Your session expired. Please sign in again.")
                st.rerun()
            else:
                st.error(
                    response_message(
                        response,
                        f"Upload failed (HTTP {response.status_code}). Please try again.",
                    )
                )
    else:
        st.info("Choose a photo or video above to preview your post.")


@st.dialog("Delete this post?")
def delete_post_dialog(post_id):
    st.write("This will remove the post from your feed. This action cannot be undone.")
    confirm_col, cancel_col = st.columns(2)
    if confirm_col.button(
        "Delete post",
        type="primary",
        use_container_width=True,
        key=f"confirm_delete_{post_id}",
    ):
        response, err = api_request(
            "DELETE", f"/posts/{post_id}", headers=get_headers()
        )
        if err:
            st.error(err)
        elif response.status_code == 200:
            clear_feed_cache()
            st.session_state.confirm_delete_id = None
            st.session_state.flash_message = "Post deleted."
            st.rerun()
        elif response.status_code == 401:
            clear_authentication()
            st.warning("Your session expired. Please sign in again.")
            st.rerun()
        else:
            st.error(response_message(response, "Could not delete this post."))

    if cancel_col.button(
        "Cancel",
        use_container_width=True,
        key=f"cancel_delete_{post_id}",
    ):
        st.session_state.confirm_delete_id = None
        st.rerun()


def render_post(post):
    if not isinstance(post, dict) or not post.get("id") or not post.get("url"):
        st.error("Received an invalid post.")
        return
    if post.get("file_type") not in {"image", "video"}:
        st.error("Received a post with an unsupported media type.")
        return

    with st.container(border=True):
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
                if st.button(
                    "🗑️",
                    key=f"delete_{post['id']}",
                    help="Delete post",
                ):
                    st.session_state.confirm_delete_id = post["id"]
                    st.rerun()
                if st.session_state.confirm_delete_id == post["id"]:
                    delete_post_dialog(post["id"])

        caption = post.get("caption", "")
        if post["file_type"] == "image":
            st.image(post["url"], use_container_width=True)
        else:
            st.video(post["url"])
        if caption:
            st.caption(caption)


def request_feed_page(offset):
    response, err = api_request(
        "GET",
        "/feed",
        headers=get_headers(),
        params={"limit": FEED_PAGE_SIZE, "offset": offset},
    )
    if err:
        return None, err, None
    if response.status_code != 200:
        return (
            None,
            response_message(response, "Could not load the feed."),
            response.status_code,
        )

    payload = response_json(response)
    if not isinstance(payload, dict) or not isinstance(payload.get("posts"), list):
        return None, "The server returned an invalid feed response.", response.status_code
    return payload["posts"], None, response.status_code


def feed_page():
    header_col, refresh_col = st.columns([5, 1])
    header_col.title("Your feed")
    header_col.caption("The latest posts from your community.")
    if refresh_col.button("🔄 Refresh", use_container_width=True):
        clear_feed_cache()

    if st.session_state.feed_loaded_at and (
        time.monotonic() - st.session_state.feed_loaded_at > FEED_CACHE_SECONDS
    ):
        clear_feed_cache()

    if not st.session_state.feed_loaded_at:
        with st.spinner("Loading your feed..."):
            posts, error, status_code = request_feed_page(offset=0)
        if status_code == 401:
            clear_authentication()
            st.warning("Your session expired. Please sign in again.")
            st.rerun()
        if error:
            st.error(error)
            return
        st.session_state.feed_posts = posts
        st.session_state.feed_has_more = len(posts) == FEED_PAGE_SIZE
        st.session_state.feed_loaded_at = time.monotonic()

    if st.session_state.feed_has_more and st.button("Load more posts"):
        with st.spinner("Loading more posts..."):
            more_posts, error, status_code = request_feed_page(
                offset=len(st.session_state.feed_posts)
            )
        if status_code == 401:
            clear_authentication()
            st.warning("Your session expired. Please sign in again.")
            st.rerun()
        if error:
            st.error(error)
        else:
            st.session_state.feed_posts.extend(more_posts)
            st.session_state.feed_has_more = len(more_posts) == FEED_PAGE_SIZE
            st.session_state.feed_loaded_at = time.monotonic()

    posts = st.session_state.feed_posts

    if not posts:
        st.info("Your feed is empty. Be the first to share something!")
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
        st.markdown("### 🚀 Social Share")
        st.caption("Share the moments that matter.")
        st.divider()
        user_email = html.escape(str(st.session_state.user.get("email") or "?"))
        with st.container(border=True):
            st.markdown(
                f"""
                <div class="post-header">
                    <div class="avatar">{html.escape(initials_for(user_email))}</div>
                    <div class="post-meta">
                        <span class="post-email">{user_email}</span>
                        <span class="post-date">Signed in</span>
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )

        if st.button("Logout", use_container_width=True):
            clear_authentication()
            st.rerun()

        st.divider()
        page = st.radio(
            "Navigate",
            ["🏠 Feed", "📸 Upload"],
            key="navigation_page",
            label_visibility="collapsed",
        )
        st.caption("Posts can include images or videos up to 100 MiB.")

    if page == "🏠 Feed":
        if flash_message:
            st.success(flash_message)
        feed_page()
    else:
        upload_page()