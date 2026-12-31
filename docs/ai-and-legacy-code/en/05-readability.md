# 05 · Seven lines saved at the next reader’s expense

[English overview](README.md) · [中文版](../zh/05-readability.md)

**Ask the author to price each refactor. At acceptance, have the lead read the entire change as a maintainer.** The first check can catch a casual extraction. The second shows what a series of individually reasonable edits will cost the next person debugging the ordinary path.

## A reading test

I asked Neon, my lead, how many shared functions we'd touched for restart recovery.

No changes to shared modules, it said. Four shared business functions had “zero behavioral changes.” It even marked one edit as high value.

Here's that edit recast as report export code. Ordinary exports and recovery needed similar options. Codex saved seven lines by extracting a function.

```python
options.update(build_export_options(
    job_id, report_id, locale, file_type,
    hide_drafts, timezone, columns,
))
```

From this snippet alone, can you answer two questions?

1. Which field gets the user's chosen `locale`?
2. Is the option to hide drafts still called `hide_drafts` downstream?

I have to open another function, count to the third and fifth arguments, then inspect the return value. Here's the old shape of the code.

```python
options["job_id"] = job_id
options["report_id"] = report_id
options["output_locale"] = locale
options["format"] = file_type
options["exclude_unpublished"] = hide_drafts
options["timezone"] = timezone
options["columns"] = columns
```

Lines three and five. There are my answers.

What about keyword arguments? They'd certainly help me see what I was passing in third place. **To find out why the receiver sees `exclude_unpublished`, I still have to open the helper.**

Imagine the bug report says, “I checked Hide drafts. Why are drafts in my file?” That mapping is exactly what I'm looking for. You've hidden the two lines I need most and told me how much cleaner the code looks.

## Who actually saved seven lines?

Codex pointed out a real risk. Duplicate the mapping and eventually someone will update only one copy. I asked it to finish the accounting.

| Who pays | What changes |
| --- | --- |
| Author of the feature | One fewer mapping to maintain, less chance of missing an update |
| Maintainer debugging an ordinary export | An extra jump, seven positional arguments to match up, then a search for the output fields |
| Reviewers and testers | More work to show that ordinary exports, listeners and completion handling still work |

If both paths enforced the same tricky business rule, I'd seriously consider a single implementation. Take deciding which completed jobs must never be delivered. Get one copy wrong and someone could receive a file they shouldn't.

Here we had a handful of similar assignments. The new path could spell them out locally. I wasn't willing to make every reader of the ordinary path take that detour.

There was another catch. Neon had checked the directories for changes to shared modules. It missed functions inside business files that several flows already called. **To find out how widely a function is shared, look at its callers.**

## Reading three revisions side by side

| Revision | Reason for the change | What a new maintainer has to do |
| --- | --- | --- |
| Extract the helper | Share option building between exports and recovery | Leave the ordinary flow to match positions to fields |
| Undo the extraction | Restore the original assignments | Read the mapping on the spot |
| Simplify recovery | Reduce jumps between status checks and follow-up work | Follow the code as it waits for valid state, checks for completion during the outage and restores the next step |

Each commit came with a reasonable explanation. My real question was, **if someone handed me all these changes at once today, would I sign off?**

I asked the lead to put the previous reviews aside and read from the version where the task began. Trace an export with no restart first. Mark every place you have to leave the flow just to understand it. Then walk through recovery and see which detours earn their keep.

## What evidence would convince me we left the old path alone?

I compared five core functions in the tracker with the revision where we started. I've substituted their roles in the export example for the original names.

| Everyday responsibility | Functions | Compared with the starting point |
| --- | ---: | --- |
| Start a single export or a batch | 2 | Identical source |
| Advance to the next item in the queue | 1 | Identical source |
| Register a listener | 1 | Identical source |
| Handle completion and advance the workflow | 1 | Identical source |

One change on the other side earned its place. An ordinary listener can find a job in the running list. During recovery the job may already have finished and disappeared. That path needs the job ID already identified by the completion event. A maintainer can see where the paths diverge and where they meet again.

The last simplification touched two production files, added 34 lines and removed 35. One line saved. Hell of a headline.

I'd rather show the next developer the two field mappings they can read in place and the five core functions they can skip reviewing. Both smoke tests after that last edit passed, one restart while idle and one during execution. I kept [a separate record of which tests ran on which revision](06-testing.md).

## Who should read it again?

I did try a dedicated reviewer whose only job before release was to follow the code as a human reader. It found no blockers and suggested renaming a private method. The lead called it a day.

I haven't compared the two approaches on identical tasks to measure what each misses. For routine work I prefer to save the extra call. **I reuse the lead and explicitly ask it to switch to the maintainer's perspective at acceptance.** The same Neon that challenged a functional finding from Codex approved this refactor in that very review. I've learned what happens when I assume every perspective will come naturally.

## Two checks I put in JoeySkills

**During implementation, for the author.** A translated excerpt from the coding rules at the time.

> Do not directly edit existing shared business functions without explicit human approval. This includes incidental renames, removing duplication for a new feature and extracting a helper from the existing path.

That approval boundary was my choice for this codebase. If a change is necessary, show me the affected callers, what we'd lose by editing only the new path and what alternatives we have. Wait for my decision.

**At acceptance, for the lead.** Here's the prompt I took away from the experience.

> Imagine tomorrow is your first day maintaining this code. Read the entire diff against the revision where the task began.
>
> Trace an ordinary request from entry to result, then read the new branch. Mark the jumps you had to make just to understand the code.
>
> Check actual callers. List stable functions touched only to remove duplication, rename something or accommodate the new feature.
>
> For each edit, what would we lose by reverting the whole thing? Use source and test results to justify keeping or reverting it.

---

[04 Review](04-reviews.md) · [Overview](README.md) · [06 Testing](06-testing.md)
