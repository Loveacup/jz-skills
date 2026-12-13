# GitHub Sync Workflow for CQI Updates

> When updating CQI documents for skills that belong to a GitHub showcase repository.

## Trigger

After updating a skill's CQI plan or skill files locally, if that skill is tracked in a GitHub repository (e.g. `Loveacup/jz-skills`), sync the verified changes back into the repository.

## Steps

1. **Identify the local skill copy and repository path**
   - Installed skill directory: `~/.agents/skills/<skill-name>/` (or `<project>/.agents/skills/<skill-name>/`)
   - Repository skill directory: `<repo-dir>/skills/<skill-name>/`

2. **Compare installed copy vs repository**
   ```sh
   diff -r ~/.agents/skills/<skill-name> <repo-dir>/skills/<skill-name>
   ```

3. **Copy updated skill files into the repository**
   ```sh
   cp ~/.agents/skills/<skill-name>/SKILL.md <repo-dir>/skills/<skill-name>/
   cp -r ~/.agents/skills/<skill-name>/references/* <repo-dir>/skills/<skill-name>/references/
   ```

4. **Commit and push (with explicit user authorization)**
   ```sh
   cd <repo-dir>
   python3 scripts/verify_repo.py
   git add skills/<skill-name>/
   git commit -m "<skill-name>: <brief description of changes>

   - <change 1>
   - <change 2>"
   git push origin main
   ```

## Checklist

- [ ] Installed vs repository diff reviewed
- [ ] Copied cleanly into `skills/<skill-name>/` without cache residue
- [ ] `verify_repo.py` passes with 0 errors
- [ ] Commit message describes the changes
- [ ] Pushed only when explicitly authorized by the user
