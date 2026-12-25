# 📸 Social Share

A full-stack social media application built using **FastAPI**, **Streamlit**, **PostgreSQL**, and **ImageKit**. Users can register, log in securely using JWT authentication, upload images/videos, browse a social feed, and manage their own posts.

---

## 🚀 Features

- 🔐 JWT Authentication (FastAPI Users)
- 👤 User Registration & Login
- 📸 Upload Images & Videos
- 📦 Uploads up to 100 MiB
- ☁️ Cloud Media Storage with ImageKit
- 📝 Create Posts with Captions
- 📰 Social Feed
- 🗑️ Delete Your Own Posts
- 🔒 Protected API Endpoints
- ⚡ Async FastAPI Backend
- 🗄️ PostgreSQL Database
- 🎨 Interactive Streamlit Frontend

---

## 🛠️ Tech Stack

### Frontend
- Streamlit

### Backend
- FastAPI
- SQLAlchemy (Async)
- FastAPI Users
- JWT Authentication
- Python

### Database
- PostgreSQL

### Cloud Storage
- ImageKit

---

## ⚙️ Installation

### 1. Clone the Repository

```bash
git clone https://github.com/DheerajDev-leper/Social-Share.git
cd Social-Share
```

---

### 2. Create Virtual Environment

```bash
python -m venv venv
```

Activate it

**Windows**

```bash
venv\Scripts\activate
```

---

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

---

### 4. Configure Environment Variables

Create a `.env` file.

```env
DATABASE_URL=postgresql+asyncpg://username:password@localhost:5432/database_name

AUTH_SECRET=your_secret_key

IMAGEKIT_PRIVATE_KEY=your_private_key

IMAGEKIT_PUBLIC_KEY=your_public_key

IMAGEKIT_URL=https://ik.imagekit.io/your_imagekit_id
API_BASE_URL=http://localhost:8000
```

The backend enforces a 100 MiB per-file limit. Streamlit's uploader ceiling is
configured in `.streamlit/config.toml` to allow for unit differences; the
backend remains authoritative.

---

### 5. Run FastAPI Backend

```bash
uvicorn app.app:app --reload
```

Backend API:

```
http://127.0.0.1:8000
```

Swagger Documentation:

```
http://127.0.0.1:8000/docs
```

---

### 6. Run Streamlit Frontend

```bash
streamlit run frontend.py
```

Frontend:

```
http://localhost:8501
```

---

## 📌 API Endpoints

| Method | Endpoint | Description |
|---------|----------|-------------|
| POST | `/auth/register` | Register a new user |
| POST | `/auth/jwt/login` | Login |
| GET | `/users/me` | Get current user |
| POST | `/upload` | Upload image/video |
| GET | `/feed` | Get all posts |
| DELETE | `/posts/{post_id}` | Delete a post |

---


## 👨‍💻 Author

**Dheeraj Malviya**

GitHub: https://github.com/DheerajDev-leper

---

## ⭐ Support

If you found this project helpful, consider giving it a ⭐ on GitHub.
