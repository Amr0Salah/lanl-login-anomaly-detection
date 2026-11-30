# Contributing: Commit Convention

This follows [Conventional Commits](https://www.conventionalcommits.org/), with an extra `results` type for saved results.

## Format

```text
type(scope): short summary

Why the change was made, plus any important details or limits.

Process: what was tried, what changed and why (when useful).
```

## Types

| Type | Use for |
|---|---|
| `feat` | A new script, model, feature or report function |
| `fix` | A correction to wrong code, data or text |
| `refactor` | A code change that does not change results |
| `results` | Saved results: tables, figures, alerts and built report pages |
| `docs` | Documentation, or report text that is not a correction |
| `test` | Automated tests |
| `chore` | Setup, packages, folders and Git settings |

## Scopes

| Scope | Covers |
|---|---|
| `repo` | Setup, README and the whole project |
| `data` | Loading and preparing data |
| `eda` | Data and feature exploration |
| `cases` | Account investigations |
| `model` | v1–v3 anomaly models |
| `experiments` | Code or results shared by the additional experiments |
| `als` | ALS recommendations |
| `gru` | GRU next-computer prediction |
| `ueba` | Second UEBA detector |
| `mlops` | CI, CE, CT, MLflow and the champion model |
| `report` | HTML report |
| `process` | Project process record |

Use one scope per commit. Add a new scope only for a new part of the project, and add it to this table.

## Message rules

1. **Start the summary with a verb**, such as `add`, `fix` or `record`. Use lower case except for names and acronyms, and do not end with a full stop.
2. **Keep the first line to 72 characters or fewer**, including the type and scope.
3. **Be specific.** Use `fix(eda): include day 27 in new-pairs chart`, not `fix: update chart`.
4. **Add a body when the reason or effect is not obvious.** Explain why the change was made, not every line that changed. Wrap lines at about 72 characters.
5. **Include important limits.** Say when results use simulated attacks, or when a model was chosen using its test data. **Do not describe simulated results as real attack detection.**
6. **Add a `Process:` paragraph** when earlier attempts, mistakes or changes help explain the result. Only include what is known, and do not guess the reasons for past decisions.
7. **Do not add AI co-author or "generated with" lines.** The README explains how AI was used.

## What goes in each commit

1. **Make one logical change per commit.** Do not mix unrelated changes.
2. **Commit code first, then its results.** This keeps code changes easy to review. Until the results commit, the saved results may be out of date. If the code affects results, say so in its commit body.
3. **Keep results from the same run together**, including their tables, figures and reports. The commit body must include the command and the main results. Compare them with the previous results if there are any, **including results that got worse**.
4. **Update the report in order:** result files, then `content.html`, then the built pages in `results/reports/`. If numbers in the text are wrong, use `fix(report)`. Never edit the built pages by hand.
5. **Commit tests with the code they check.** Use `test` only when adding tests without changing the code.
6. **Update public documentation with the change it describes**, unless it is a separate piece of work.
7. **Update `docs/PROCESS.md` in its own commit at the end of each piece of work.** Explain what was tried, what changed and why. Keep earlier entries. If one is wrong, add a dated correction.
8. **Never commit** raw or prepared data, trained models (except the two [champion files](#champion-model)), passwords, API keys, `.venv/` or ignored local files. Do not use `git add -f` to include ignored files.

## Before each commit

1. Run the changed script or its tests. If the full run takes too long, do a smaller check and **say what was not tested** in the commit body.
2. Stage files by name. **Do not use `git add .` or `git add -A`.**
3. Check `git diff --cached --stat` and `git diff --cached`. Make sure only the intended changes are staged.
4. Check for private information, large files and broken links.
5. After committing, check `git show --stat HEAD` and `git status`.

## Branches and history

- Put the starting commits directly on `main`. After that, use a branch for each piece of work, such as `fix/new-foreign` or `feat/model-evaluation`.
- **Review the branch before merging it into `main`.** Keep its separate commits instead of squashing them.
- **Do not rewrite history after it has been pushed.** Use `git revert` or a new `fix` commit instead.
- **Do not backdate commits.** Commit dates should show when the commits were made.
- Commit only approved work. **Pushing and publishing need separate approval.**
- After important milestones, consider adding a tag, such as `v0.1.0`.

## Champion model

The [MLOps plan](docs/MLOPS_PLAN.md) allows **only these two model files** in Git:

- `models/champion/model.joblib`
- `models/champion/model.json`

Always commit them together. They can only be changed in these ways:

| Change | How |
|---|---|
| **Add the first champion or restore an earlier one** | Use a reviewed pull request. Explain the reason in the commit body. |
| **Promote a new champion** | A maintainer starts CT on `main`. CT can commit both files directly to `main` **only if every promotion rule passes**. This is an exception to the review and push rules above. |

- CT commits use `github-actions[bot]` and the `results(mlops)` type and scope. They must include the run link, main results and limits. **Do not include personal email addresses or AI attribution.**
- CT must stop if `main` has changed since the run started. **It must never force-push.**
- Approved CT and CE runs can update the MLflow history in its GitHub Release. Publishing new data still needs separate approval.
- Changes to promotion rules, benchmarks or candidates need a reviewed pull request **before the candidate is tested**.
- A promotion is not a deployment and **does not approve the model for real use**.

## Example: fixing `new_foreign`

If the planned fix goes ahead, the branch `fix/new-foreign` could have these commits:

```text
fix(model): use only earlier logins to identify computer owners
fix(model): separate unknown owners from other users
results(model): record v1-v3 results after ownership fix
fix(report): update v1-v3 results and new_foreign warning
results(report): rebuild pages with updated v1-v3 results
docs(repo): update v1-v3 results in documentation
docs(process): record new_foreign fix and its effect
```

The first two commits would include tests. The final commits would depend on what is changed and what the results show.
