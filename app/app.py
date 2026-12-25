from fastapi import FastAPI, HTTPException, File, UploadFile, Form, Depends, Query
from app.schemas import PostResponse, FeedResponse, UserRead, UserCreate, UserUpdate
from app.db import Post, create_db_and_tables, get_async_session, User
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.exc import SQLAlchemyError
from contextlib import asynccontextmanager
from sqlalchemy import select
from starlette.concurrency import run_in_threadpool
from app.images import imagekit
import logging
import os
import uuid
import tempfile
from app.users import auth_backend, current_active_user, fastapi_users

# Server-side upload limits. The frontend already restricts file types, but
# nothing stops a direct API call from sending something else, so this must
# also be enforced here.
ALLOWED_CONTENT_TYPES = {
    "image/png", "image/jpeg", "image/jpg", "image/webp",
    "video/mp4", "video/quicktime", "video/x-msvideo",
    "video/x-matroska", "video/webm",
}
MAX_UPLOAD_BYTES = 100 * 1024 * 1024
MAX_CAPTION_LENGTH = 280
logger = logging.getLogger("social-share")


@asynccontextmanager
async def lifespan(app: FastAPI):
    await create_db_and_tables()
    yield

app = FastAPI(lifespan=lifespan)

app.include_router(fastapi_users.get_auth_router(auth_backend), prefix='/auth/jwt', tags=["auth"])
app.include_router(fastapi_users.get_register_router(UserRead, UserCreate), prefix="/auth", tags=["auth"])
app.include_router(fastapi_users.get_reset_password_router(), prefix="/auth", tags=["auth"])
app.include_router(fastapi_users.get_verify_router(UserRead), prefix="/auth", tags=["auth"])
app.include_router(fastapi_users.get_users_router(UserRead, UserUpdate), prefix="/users", tags=["users"])


@app.post("/upload", response_model=PostResponse)
async def upload_file(
        file: UploadFile = File(...),
        caption: str = Form(""),
        user: User = Depends(current_active_user),
        session: AsyncSession = Depends(get_async_session)
):
    temp_file_path = None
    bytes_written = 0
    uploaded_file_id = None

    try:
        caption = caption.strip()
        if len(caption) > MAX_CAPTION_LENGTH:
            raise HTTPException(
                status_code=422,
                detail=f"Caption must be at most {MAX_CAPTION_LENGTH} characters.",
            )

        if file.content_type not in ALLOWED_CONTENT_TYPES:
            raise HTTPException(
                status_code=415,
                detail=f"Unsupported file type: {file.content_type}",
            )

        original_name = os.path.basename(file.filename or "upload")
        safe_name = "".join(
            char if char.isalnum() or char in "._- " else "_"
            for char in original_name
        ).strip() or "upload"
        safe_name = safe_name[:255]
        suffix = os.path.splitext(safe_name)[1]
        if len(suffix) > 16:
            suffix = ""

        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as temp_file:
            temp_file_path = temp_file.name
            # Copy in chunks so we can enforce the size limit without
            # loading the whole file into memory first.
            while chunk := await file.read(1024 * 1024):
                bytes_written += len(chunk)
                if bytes_written > MAX_UPLOAD_BYTES:
                    raise HTTPException(
                        status_code=413,
                        detail=(
                            "File is larger than the 100 MiB upload limit. "
                            "Choose a smaller file and try again."
                        ),
                    )
                temp_file.write(chunk)

        if bytes_written == 0:
            raise HTTPException(status_code=400, detail="The uploaded file is empty.")

        with open(temp_file_path, "rb") as f:
            upload_result = await run_in_threadpool(
                imagekit.files.upload,
                file=f,
                file_name=safe_name,
                use_unique_file_name=True,
                tags=["backend-upload"],
            )

        if not upload_result:
            raise HTTPException(status_code=502, detail="Upload to media host failed.")

        uploaded_file_id = upload_result.file_id
        post = Post(
            user_id=user.id,
            caption=caption,
            url=upload_result.url,
            file_id=uploaded_file_id,
            file_type="video" if file.content_type.startswith("video/") else "image",
            file_name=upload_result.name
        )
        session.add(post)
        try:
            await session.commit()
            await session.refresh(post)
        except Exception:
            await session.rollback()
            try:
                await run_in_threadpool(imagekit.files.delete, uploaded_file_id)
            except Exception:
                logger.exception("Could not remove media after post persistence failed")
            raise

        return {
            "id": post.id,
            "user_id": post.user_id,
            "caption": post.caption,
            "url": post.url,
            "file_id": post.file_id,
            "file_type": post.file_type,
            "file_name": post.file_name,
            "created_at": post.created_at,
            "is_owner": True,
            "email": user.email,
        }

    except HTTPException:
        raise
    except SQLAlchemyError:
        await session.rollback()
        logger.exception("Database error while uploading post")
        raise HTTPException(status_code=500, detail="Could not save the post.")
    except Exception:
        logger.exception("Upload failed")
        raise HTTPException(status_code=502, detail="The upload could not be completed.")
    finally:
        if temp_file_path and os.path.exists(temp_file_path):
            try:
                os.unlink(temp_file_path)
            except OSError:
                logger.exception("Could not remove temporary upload file")
        await file.close()


@app.get("/feed", response_model=FeedResponse)
async def get_feed(
        session: AsyncSession = Depends(get_async_session),
        user: User = Depends(current_active_user),
        limit: int = Query(20, ge=1, le=100, description="Number of posts to return"),
        offset: int = Query(0, ge=0, description="Number of posts to skip"),
):
    # Join Post -> User directly instead of separately fetching every user
    # row and building a lookup dict; this scales far better as the user
    # table grows and avoids loading unrelated user data into memory.
    try:
        result = await session.execute(
            select(Post, User.email)
            .join(User, Post.user_id == User.id)
            .order_by(Post.created_at.desc(), Post.id.desc())
            .limit(limit)
            .offset(offset)
        )
        rows = result.all()
    except SQLAlchemyError:
        logger.exception("Database error while loading feed")
        raise HTTPException(status_code=500, detail="Could not load the feed.")

    posts_data = [
        {
            "id": post.id,
            "user_id": post.user_id,
            "caption": post.caption,
            "url": post.url,
            "file_id": post.file_id,
            "file_type": post.file_type,
            "file_name": post.file_name,
            "created_at": post.created_at,
            "is_owner": post.user_id == user.id,
            "email": email,
        }
        for post, email in rows
    ]

    return {"posts": posts_data}


@app.delete("/posts/{post_id}")
async def delete_post(
        post_id: str,
        session: AsyncSession = Depends(get_async_session),
        user: User = Depends(current_active_user),
):
    try:
        post_uuid = uuid.UUID(post_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid post id.")

    try:
        result = await session.execute(select(Post).where(Post.id == post_uuid))
        post = result.scalars().first()
    except SQLAlchemyError:
        logger.exception("Database error while loading post for deletion")
        raise HTTPException(status_code=500, detail="Could not delete the post.")

    if not post:
        raise HTTPException(status_code=404, detail="Post not found")

    if post.user_id != user.id:
        raise HTTPException(status_code=403, detail="You don't have permission to delete this post")

    try:
        await session.delete(post)
        await session.commit()
    except SQLAlchemyError:
        await session.rollback()
        logger.exception("Database error while deleting post")
        raise HTTPException(status_code=500, detail="Could not delete the post.")

    if post.file_id:
        try:
            await run_in_threadpool(imagekit.files.delete, post.file_id)
        except Exception:
            logger.exception("Post deleted, but ImageKit media cleanup failed")

    return {"success": True, "message": "Post deleted successfully"}
