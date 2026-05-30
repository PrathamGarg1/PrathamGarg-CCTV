# Fix Git Push Errors

## What went wrong

| Error | Cause | Fix |
|-------|--------|-----|
| `src refspec main does not match any` | Your branch was named **`master`**, not `main` | Now renamed to **`main`** |
| `zsh: command not found: #` | You pasted a comment line `# ...` into the terminal | Don't paste lines starting with `#` |
| Huge commit (wandb, yolov8*.pt) | Accidentally committed ML artifacts | Removed in latest commit |

## Push now (3 commands)

**1. Create empty repo on GitHub** (website): New repository → name it e.g. `store-intelligence` → **do not** add README.

**2. Add remote** (replace YOUR_USER and REPO):

```bash
cd retail-vision-analytics-main
git remote add origin https://github.com/YOUR_USER/REPO.git
```

**3. Push:**

```bash
git push -u origin main
```

Or use the helper:

```bash
./scripts/git_push.sh
```

## If remote already exists but push failed

```bash
git branch          # should show * main
git push -u origin main
```

Not `git push origin main` if you're still on `master`.

## After push

1. GitHub → **Actions** → wait for **Submission Gate** to turn green (runs Docker in the cloud).
2. Share repo link + invite reviewer.
3. Optional live API: https://podshorts--store-intelligence-api-fastapi-app.modal.run

## Do NOT commit again

These are now in `.gitignore`:

- `CCTV Footage/`, `*.mp4`, `*.pt`, `wandb/`, `runs/`, `.venv/`
