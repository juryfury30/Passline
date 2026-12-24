# GitHub Setup — One Shared Repository, Four Member-Owned Workstreams

## Recommended repository name

`smart-cloud-kitchen-management`

## 1. Create the shared repository

1. One team member creates a new GitHub repository.
2. Choose a clear description: “Procedural Python and Streamlit cloud-kitchen management project.”
3. Keep it private during development if the team prefers.
4. Add the other three teammates as collaborators.
5. Each member clones the same repository.

## 2. First upload

From the project root:

```bash
git init
git add .
git commit -m "Initial procedural cloud kitchen project"
git branch -M main
git remote add origin https://github.com/YOUR-TEAM/smart-cloud-kitchen-management.git
git push -u origin main
```

Replace the example URL with the actual repository URL from GitHub.

## 3. Branch ownership

Use one branch per workstream:

| Member | Suggested branch | Main files |
|---|---|---|
| Member 1 | `backend-inventory-storage` | `backend/storage.py`, `backend/inventory.py`, `backend/menu.py`, `data/` |
| Member 2 | `backend-orders-scheduler` | `backend/orders.py`, `backend/scheduler.py`, `backend/analytics.py`, `tests/` |
| Member 3 | `frontend-customer` | `ui/customer.py` |
| Member 4 | `frontend-manager-integration` | `app.py`, `ui/manager.py`, `README.md`, `docs/` |

## 4. Daily Git workflow

Before starting:

```bash
git checkout main
git pull
git checkout -b your-branch-name
```

After making and testing changes:

```bash
git add your/changed/files
git commit -m "Describe the change clearly"
git push -u origin your-branch-name
```

Open a Pull Request on GitHub. Another teammate should review it before merging to `main`.

## 5. Avoid integration conflicts

- Do not rename keys in menu, inventory, order or settings dictionaries without informing the whole team.
- Do not change backend function arguments or return formats without coordinating.
- Frontend members should call backend functions rather than duplicate stock or scheduling logic.
- Run `python tests/test_backend.py` before every Pull Request.
- Never commit `.streamlit/secrets.toml`, passwords or personal access tokens.
- Keep the sample data in `data/sample/` unchanged unless the team intentionally updates the starter demo.

## 6. Before final submission

- Merge all four workstreams into `main`.
- Clone the repository into a fresh folder and follow README instructions.
- Run the backend tests.
- Start Streamlit and complete the full demo.
- Reset the sample data.
- Confirm screenshots, report and poster match the final application.
