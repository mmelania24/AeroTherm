# Deployment guide (GitHub + Streamlit Community Cloud)

> Nothing has been published. Do these steps yourself when you are ready; publishing makes the code visible to anyone you share it with.

## 1. Check the repository contents
* `.gitignore` excludes `Course Content/`, `Course Materials/`, `Project Instructions/`, `.venv/`, caches and
  `.streamlit/secrets.toml`. Run `git status` before your first commit and confirm none of those appear.
* The app needs no secrets, API keys or credentials.

## 2. Create the GitHub repository
```bash
cd "Thermo Project"
git init
git add .
git status            # verify: no course PDFs, no .venv, no screenshots of emails
git commit -m "AEROTHERM: AME 310 Category 6 interactive project"
git branch -M main
git remote add origin https://github.com/<your-username>/aerotherm.git
git push -u origin main
```
Create the empty repository on github.com first (Private is fine, but Streamlit Cloud must be authorised to read it).

## 3. Deploy on Streamlit Community Cloud
1. Go to https://share.streamlit.io and sign in with GitHub.
2. **Create app** → select the repository, branch `main`, main file `app.py`.
3. Advanced settings → choose the newest Python offered (3.12+). If an install fails, the error names the package; the pins in `requirements.txt` are minimum versions.
4. Deploy. The first build installs `requirements.txt` (a few minutes).
5. To make the app private: App settings → Sharing → "Only specific people can view this app" → add your
   professor's email (the assignment asks for a private link).

## 4. After deploying, check
* Static files: open `https://<your-app>.streamlit.app/app/static/vendor/three.module.min.js`; it should download
  JavaScript. (`.streamlit/config.toml` sets `enableStaticServing = true`.)
* Open Fly: the 3D scene loads, W adds throttle, T toggles Thermal Vision.
* Open Validation: 51/51 checks pass.

## Troubleshooting
| Symptom | Fix |
|---|---|
| "3D engine failed to load" in Fly | Static serving is off: make sure `.streamlit/config.toml` is committed |
| Slow 3D on an old laptop | Settings → 3D graphics quality → low |
| App sleeps after inactivity | Normal on Community Cloud: open the link and press "wake up" |
