# BitCarbon website

Run in VS Code:
1. File > Open Folder > bitcarbon-website
2. Install the Live Server extension
3. Right-click index.html > Open with Live Server

Or just double-click index.html.

Edit colors in assets/css/style.css (top :root block).
Put your own hero photos in assets/img/ and set them in the .slide style="--g:url(assets/img/photo.jpg) center/cover".


---

## BCOX Portal (login + Django backend)

The `BCOX` page is now a role-based login. The Django API lives in `backend/`.

| Username | Password | Role | Opens |
|---|---|---|---|
| superadmin | SuperAdmin@123 | superadmin | admin.html |
| administrator | Administrator@123 | administrator | admin.html |
| partner | Partner@123 | partner | admin.html |
| user | User@123 | user | user.html |

Change these passwords in `backend/accounts/management/commands/seed_users.py` and re-run `python manage.py seed_users`.

### First-time setup (Windows PowerShell)
```powershell
cd backend
.\setup.bat
```

### Every time
Terminal 1 (leave open):
```powershell
cd backend
.\run.bat
```
Then open the project folder in VS Code, right-click `bcox.html` and choose "Open with Live Server" (port 5500).
Do not open the pages by double-clicking; the browser blocks API calls from `file://`.

### Manual setup (any OS)
```
cd backend
python -m venv venv
venv\Scripts\Activate.ps1        (Mac/Linux: source venv/bin/activate)
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_users
python manage.py runserver
```

Django admin (superadmin only): http://127.0.0.1:8000/django-admin/

### Files
- Frontend: `bcox.html` (login), `user.html`, `admin.html`, `assets/js/{auth,login,user,admin}.js`, `assets/css/portal.css`
- Backend: `backend/accounts` (users and roles, login), `backend/credits` (CCU requests, retire, activity)
- API address used by the frontend: `API` constant at the top of `assets/js/auth.js`

### Before going live
Set `DJANGO_SECRET_KEY`, `DJANGO_DEBUG=0`, `DJANGO_ALLOWED_HOSTS`, `CORS_ALLOWED_ORIGINS`, serve over HTTPS, change all seed passwords, and update `API` in `auth.js`.
Approving a request updates the database only; on-chain minting on Polygon is not wired in yet.
