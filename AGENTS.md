# Repository rules

- No build output in git: no archives, reports, renders or quotation packages. Rebuild them with the scripts.
- Track an image only when a `README.md` embeds it.
- Markdown goes stale. Write it only for agent rules and skills, short READMEs as entry points, and hands-on
  steps that code cannot express. No reports, changelogs, order lists or tables copied from code or CSV.

`python3 scripts/check_repo.py` enforces the first two rules.
