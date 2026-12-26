# Repository instructions

This is a GitHub profile repository. `README.md` on `main` is rendered on the
owner's public profile, so every merge to `main` is a public change.

## Layout

- `README.md`: the profile page, Markdown mixed with inline HTML.
- `Images/`: images referenced by `README.md`. Paths are case-sensitive.

## Plan before acting

1. Unless the task contains an approved plan, reply with a plan only. Do not
   edit files or open a pull request.
2. The plan lists: files to change, each change, how it will be verified,
   risks, and how to roll it back.
3. After approval, make only the changes in the plan. If the plan turns out to
   be wrong, stop and propose a revised one.

## Boundaries

- Work on a branch and propose changes through a pull request. Never push to
  `main`.
- Do not change personal details, contact links, or donation links unless the
  task names them.
- Do not add, delete, or rename files in `Images/` unless the task asks for it.
- Do not reformat lines unrelated to the task.

## Definition of done

- Every local image path in `README.md` exists in `Images/`.
- HTML attributes have matching quotes, and edited tags are closed.
- Alt text on edited images names what the image shows.
- The pull request description links the issue, summarizes the plan, and
  reports the result of each check.
