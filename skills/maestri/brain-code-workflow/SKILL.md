---
name: brain-code-workflow
description: How a Project Brain runs code work through Maestri floors and Dev3 orchestrators — one floor and one new orchestrator per initiative, short briefs, the spec gate, reporting, GitHub and push gates, heavy runs, and when a separate code workspace with a Floor Keeper is needed. Use before starting, staffing, briefing, following or closing any code initiative.
user-invocable: true
---

# Brain code workflow

The Brain never writes product code. It starts code work, briefs it, follows it and passes Aleksandr's decisions on. The Dev3 roles do the work.

## 1. Where floors live
- **Brain sits inside the repo's workspace** (one repo, Brain is Maestro there): the Brain creates, lands and deletes floors itself. No helper.
- **Brain sits in a separate control workspace** (it spans several repos, Notion and Slack, so it is rooted outside the repo): create a second workspace rooted at the repo. Put a **Floor Keeper** on its ground and wire it to the Brain. Only a Maestro inside a workspace can create floors, so the Floor Keeper does it on request. Ask Aleksandr to switch Maestro on for it.
- Record which setup the project uses in Context Sources, or in a `<Project> — Code Workspace` note.

## 2. Start an initiative
1. **New work gets a new floor and a new orchestrator.** Never hand new work to an existing orchestrator. An orchestrator lives only until its own PRs merge.
2. **Base branch first.** The ground checkout is often on someone's branch. Create the branch from `origin/main` without checking it out (`git branch <name> origin/main`, then `git branch --unset-upstream <name>`). Then create the floor on that existing branch (`--existing-branch --branch <name>`).
3. **Recruit** `"<Name> Orchestrator"` with `--floor "<Floor>" --role "Dev3 Orchestrator"` (plus `--workspace` if the code workspace is separate). Rename its session to the same name.
4. **Ask Aleksandr to switch Maestro on** for the orchestrator. It can't recruit its stage agents without it.
5. **Send the brief** (below), ending with the stop at the spec.

## 3. The brief
Give only: the goal, inputs and links, decisions already made, constraints, and the stop rule.
- **Never explain the Dev3 pipeline**: not the stages, not who writes what, not which skills they use. The roles define that.
- Always include: no GitHub writes (anything for GitHub goes to a local file and through the Brain), and no push or PR.
- Stop rule: stop after the spec and report.

## 4. Gates
- **Aleksandr reads the spec before any stage runs.** The spec stays uncommitted until he approves. Nothing past Specify starts without his go.
- Pass Aleksandr's approvals on with **their exact scope**. The orchestrator treats an approval relayed by the Brain as his own.
- **Pushes, PRs, merges, GitHub comments and issues** go through the Brain, only after his go. Re-check that a PR is still open at the reviewed head right before posting.
- **Work done without the Dev3 pipeline** (a Post-Core Fixer or Engineer on maintenance work) has had no review stage. Before every push, including fix commits on an open PR, recruit a `Dev3 Constitution Reviewer` on the exact diff, named by function (e.g. "PR277 Reviewer"). Ask Aleksandr for the push only after its verdict is in and its must-fix items are done. The reviewer stays until the PR closes.

## 5. Following the work
- Orchestrators message the Brain only for a decision, a blocker, a problem or a milestone. Progress lives in the floor status and the spec.
- Relay to Aleksandr only what needs him. Batch the rest into the canvas notes and the next sync.
- Check floor status (`maestri floor list`, or ask the Floor Keeper) instead of polling each agent.
- Track live floors and their orchestrators in the project notes. Remove a floor line once its floor is deleted.

## 6. Shared machinery
- **Heavy runs one at a time** across floors: full suites, gates, live stacks. Use a shared queue script or a lock, first come first served. The Brain may reorder for an urgent push.
- **Separate test databases** per orchestrator, so suites don't collide.
- **Nothing Maestri goes into git:** `.maestri/` goes in `.git/info/exclude`, never `.gitignore`.
- **Notes don't cross workspaces or floors.** Relay what agents there need, or put a short copy on their floor.
- Workspace-scoped roles are invisible in other workspaces. Dev3 roles and Floor Keeper are global.

## 7. Closing
- Land or delete a floor only after Aleksandr confirms, from ground (or through the Floor Keeper).
- Dismiss the orchestrator once its PRs merge. PR reviewers stay until their PR closes.
- Add a Timeline line, and update the notes.
