# Tonne

A beginner-friendly video-sharing website starter built with:
- **HTML** for page structure (Jinja templates)
- **CSS** for responsive styling
- **JavaScript** for browser-side interactions
- **Python + Flask** for routes, accounts, uploads, and backend logic
- **SQLite + SQL** for users, videos, and likes

## Run locally

1. Install Python 3.10 or newer.
2. Open a terminal in this folder.
3. Create and activate a virtual environment:
   - macOS/Linux: `python -m venv .venv && source .venv/bin/activate`
   - Windows: `py -m venv .venv && .venv\\Scripts\\activate`
4. Install dependencies: `pip install -r requirements.txt`
5. Start the app: `python app.py`
6. Visit `http://127.0.0.1:5000`.

The SQLite database (`tonne.db`) is created automatically on first run.
Uploaded videos are stored in `uploads/`.

## Included features

- Create an account and sign in
- Password hashing (passwords are not stored as plain text)
- Browse and search videos
- Upload MP4, WebM, and MOV videos
- Watch videos with the browser's native video player
- Like videos
- Basic related-video list

## Important before publishing online

This is a learning prototype, not a production YouTube replacement. Before public deployment:
- Set a long, random `SECRET_KEY` environment variable.
- Turn off Flask debug mode.
- Add CSRF protection, rate limiting, email verification, password reset, and moderation/reporting.
- Validate video content and enforce storage quotas; extension checks alone do not prove a file is safe.
- Use object storage and a background transcoding service for real traffic.
- Add authorization checks for deletion/editing and a privacy policy.
- Use HTTPS and a production WSGI server.

Do not upload private or sensitive videos to an experimental deployment.
