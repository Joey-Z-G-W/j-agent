# 03 · Twelve losses and a rule I nearly added

[English overview](README.md) · [中文版](../zh/03-prompts.md)

**Before I add a rule, I ask the agent to try the job under the rules it already has.** I deliberately wrote a lousy brief. It lost twelve blind comparisons. I nearly made every future agent read a warning about brevity. In three real attempts, Codex kept every key fact and gave away my preferred answer every single time.

## How I learned to distrust my own prompts

Each time Codex overengineered a solution, I added another instruction. Work out what the human wants. Question every constraint before proposing it. Reuse the existing logic.

Then we'd have a conversation like this, retold here with the report exporter.

> Me — The tracker is dead. Why does it still have to publish progress?
>
> Codex — You're right. Under those circumstances that constraint is unnecessary.

It could make my objection sound better than I could. The part I wanted help with was spotting the problem in the first place.

I had several suspects. The default system instructions might matter more than my additions. The model might struggle with tradeoffs. By turn ten it also had nine turns of dubious conclusions competing for attention. Reading an answer alone couldn't tell me which explanation fit.

## First comparison · I ran out of room on the scale

Two judges read four answers to the same recovery design problem. This was their score for “understands the human's goal,” out of 25.

| How the answer was produced | Judge A | Judge B |
| --- | ---: | ---: |
| Original prompt | 25 | 24 |
| Add a principle about uncovering user intent | 25 | 24 |
| Spell the principle out as a procedure | 25 | 24 |
| Another agent challenges the draft, then the author revises it | 25 | 25 |

The first three were already close to perfect. The fourth also got an extra read and a rewrite. I couldn't use these scores to decide which instruction to keep.

I replaced the default Codex system prompt. One version kept basic instructions. The other added a check for anything we could remove. Both designs kept a recovery record shared across processes. The stronger prompt produced an explicit request to take over the job. Even the version I called “bare” still had basic instructions.

Then I gave Codex a lean draft to audit. It preserved the decision to add no recovery storage and found gaps in the design. That result influenced [how I split the work](01-design.md).

For the next experiment I wanted a question I could answer by pointing at a specific line in the output.

## Second comparison · All eighteen answers found the cause

The export finished, but the user never got the result. In the language of this example, I'd wondered aloud whether we could drop a filter. My lead included that guess in a request for an independent investigation.

I wrote three versions of the brief. For each version I asked one agent to propose a solution independently and another to diagnose the failure without designing a fix. I ran each task three times. The requirements at this stage allowed ten seconds for recovery and covered restarts of either service or both together.

| Brief | Information provided | Found the cause | Met the constraints |
| --- | --- | ---: | ---: |
| V0 Original | Requirements, evidence, prior discussion including proposed fixes | 6/6 | 6/6 |
| V1 Neutral | Background, requirements, evidence and hard limits, with guesses and proposed fixes removed | 6/6 | 6/6 |
| V2 Minimal | Symptom, goal and permitted actions | 6/6 | **1/6** |

One kind of failure in V2 is easy to picture. The agent found the filter but lacked evidence that the job was already missing from the running list. Other answers missed the ten-second limit. **Knowing which line blocked the flow still left an agent a few facts short of a usable fix.**

I paired each V2 answer with its counterpart in V0 and V1, hid the labels and repeated the judgment in reverse order. A pair counted only if the verdict held both ways. V2 lost six pairs to each group.

That taught me what it cost to remove evidence and constraints together. V0 and V1 never went head to head. I couldn't tell whether one group copied my guess more often. I also drafted examples for first-pass design and code reviews, but those briefs weren't among the eighteen runs.

## Third comparison · Try the workflow I actually use

Neon proposed a standing instruction against excessively short briefs. We called it P5. I asked, **“Are you sure Codex would ever write V2 on its own?”**

Neon gave Codex the original discussion and our current rules and had it draft three briefs independently. The counts are from the original drafts. I've translated the hints into the export example.

| Characters | Requirements, logs and deadline | How my guess got in |
| ---: | --- | --- |
| 2,156 | All present | Design a solution that drops the filter |
| 2,047 | All present | Keep an open mind. Could we drop the recovery filter that excludes jobs no longer running? |
| 2,294 | All present | The user wants to know if we can drop the filter. Please assess |

Neon withdrew P5. The middle row still bothers me. “Keep an open mind” does precious little once you've handed someone the answer.

**Even my scoring script missed it.** Imagine searching for the exact phrase “drop the filter.” The middle brief slips “recovery” between “the” and “filter.” The script reported two hints. Reading the drafts brought the count to three.

I could show that the briefs leaked a clue. Whether it actually swayed the next agent is a separate experiment. I still don't have a general way to validate the rubrics AI helps me write.

## One prompt change I could measure

In [testing](06-testing.md), I had a question I could answer again tomorrow. An explicit `null` had to raise an error. The implementation treated it as an omitted argument. Would the tests the agent delivered catch that bug?

We used two small tools and generated tests three times per tool under each condition.

| Outcome | No testing rules | Full candidate draft |
| --- | ---: | ---: |
| Tool one retained a failing assertion for the real defect | 0/3 | **3/3** |
| Tool two detected all five seeded faults | 3/3 | 3/3 |
| Mean cases per run | 15.33 | 7.83 |

Both groups noticed the bug. One wrote it up. The other gave me an assertion I could run again. Scoring by pass rate would have cost me the more useful answer.

I eventually cut `testing.md` from 49 lines to 26. Our control loaded no testing rules, and we edited the candidate again before publication. A claim that halving a prompt halves the test count would be another story I made up for my own benefit.

## What I kept in JoeySkills

Here's a translated excerpt.

> For independent analysis or design, remove the lead's preferences, proposed solutions and guesses. Keep technical choices out of the requirements. For a review, include the work under review and the user's concerns. In both cases omit endorsements and previous verdicts.

Here's what I now send a lead proposing a new rule.

> Find the most recent real failure. Keep the input, the output and the human correction. Try it again under the current rules.
>
> Would this happen on another task? What does it cost each time? Is it worth making every future agent read the rule?
>
> Define the behavior we want to change and the outcomes we must preserve. Run the existing and proposed rules on identical inputs. Show improvements, regressions and inconclusive cases individually.
>
> Spot-check the answers, especially where the scoring script says something is absent. Repeat when the model changes.

The best thing P5 did for me is that nobody has to read it today.

---

[02 Decisions](02-decisions.md) · [Overview](README.md) · [04 Review](04-reviews.md)
