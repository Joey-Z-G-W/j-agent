# 01 · Both judges ranked my choice last

[English overview](README.md) · [中文版](../zh/01-design.md)

**Give the best simplifier a clean design brief. Give the strongest critic a concrete design to break. I decide which risks justify another mechanism I'll have to maintain.**

I used Opus 5.6 in Grok Build for design and Codex to trace code, find counterexamples, and run checks. By the end I had retired the scoring skill Codex wrote. I was also more inclined to ask it for a review.

## How a restart grew a takeover protocol

I've recast the job as a report export. A background process generates the file. A tracker reports progress and delivers the result. When the tracker restarts, the export keeps running.

The old recovery code interrupted the job and started another one. I wanted the original job to finish and the user to get one result.

Every layer of complexity in the early proposals came with a perfectly good explanation.

- The service might forget the job. Save a snapshot.
- Two processes might try to take over. Make one claim it.
- The winner might crash. Handle expiring locks, retries, and late messages.

Individually, each problem sounded worth fixing. Collectively, I'd just signed up to maintain half a scheduler.

The first thing that made me suspicious was a review that deducted points for a gap in progress updates.

The process is dead. What's it supposed to report? Worse, a freshly restarted tracker could report “no active job” before it recognized the original one, overwriting good information.

I split the question in two.

| What I asked Codex to establish | What I had to decide |
| --- | --- |
| Does the client wait through a gap or time out and resubmit? | If it waits, can we live with a brief gap? |
| What does the client do with a false idle status? | How much coordination are continuous updates worth? |

I accepted a brief gap. A client that automatically resubmits would change that decision.

## What Opus actually got

I explicitly asked for the simplest architecture. Here's a translated excerpt from the original brief.

> Respect the business goals set by the human. You can challenge any technical decision, including one the human has already approved.
>
> Derive the simplest implementation independently from the original requirements and the code as it stood before the change. Then assess whether the proposed design and edits are necessary.
>
> Review the architecture and the main workflow first, then the local details.
>
> For each defect, show a reachable scenario and a concrete consequence. Mark anything without enough evidence as unverified.

I supplied the requirements with the original ten-second recovery limit, the baseline source, and four sets of instructions covering requirements, design, coding, and testing. I withheld the competing proposals. Some examples in the instructions already hinted at how to divide responsibilities.

What impressed me was the whole category of work Opus was willing to cut.

```mermaid
flowchart TB
    A["Tracker restarts"] --> B["Resubscribe with the original job ID"]
    B --> C["Read the job record"]
    C -->|Still running| D["Wait for the original job"]
    C -->|Finished during the outage| E["Pick up the stored result"]
    D --> F["Use the existing delivery path with duplicate protection"]
    E --> F
    classDef ok fill:#dcfce7,stroke:#15803d,color:#14532d
    class F ok
```

This relies on three facts. We can recover the job ID, the background system keeps a completion record, and the delivery path recognizes duplicate results. Subscribe first, then check the record. If a notification arrives in between, the same delivery path handles the duplicate.

**The background process owned the work all along. The tracker lost a subscription. Restore the subscription.**

That gave me grounds to remove the extra snapshot transfer, takeover lock, log parsing to infer why the process died, and dedicated handoff endpoint. On your system, ask the verifier to check those three assumptions first.

## Two rounds of scoring, two trips back to the evidence

| Evaluation | Initial verdict | What I checked |
| --- | --- | --- |
| Five scored designs | Opus got 75 and was eliminated | The reviewer feared stale state but hadn't followed the remaining checks. Unable to trace a failure of the original job, it withdrew the score and the exclusion |
| Six anonymous proposals | Grok 4.7 and Codex both placed Opus last on architecture, with auxiliary scores of 52 and 61 respectively | They expected the missing coordination costs to return as we fixed edge cases. I checked which fixes actually needed new machinery |

The two rounds used different weights. Plotting 75, 52, and 61 as a trend would be a particularly elaborate way to fool myself.

Here's a hole the judges got right. Suppose recovery has until noon and the tracker restarts again at 11:59. The draft could restart the clock. With enough crashes we'd never time out.

I kept the counterexample as an acceptance check. Repeated restarts share the original deadline, calculated from the timestamp already on record. Fixing the clock was a separate decision from changing who owned the job.

**I kept the architecture. The draft still needed work.**

## Three rounds in, even Opus was getting talked into trouble

Later the job finished but the user never got a result. I let my own suggested fix slip into one brief. I couldn't count that answer as an independent design. [03 Prompt experiments](03-prompts.md) explains how I caught it.

In a separate discussion, Opus led and Codex investigated. Here's how it played out, retold with the export example.

1. Codex asked whether a cancellation just before completion could lead us to deliver a canceled report.
2. The third prototype skipped finalization if a previously running job disappeared from the running list.
3. Codex ran the normal workflow. Completed jobs also disappear. We had a report and nobody to deliver it.
4. By the fourth draft we were still patching the guard. I asked for evidence that cancellation, completion, and missed processing could coincide in the way we feared.

Opus later summed it up like this, in translation.

> I treated every theoretical possibility Codex raised as a condition for merging. That's why the design grew with every round.

We knew the running list really could be empty, so we used the completion information still available. I took responsibility for the unusual cancellation race. We left out the extra set of flags for it on this change.

Codex raised the objection and caught the regression. It did both jobs well. The person I needed to watch was whoever got to decide whether that objection justified a patch.

## The assignments I kept

Of the models I tried at the time, only Opus 5.6 gave me an architecture I wanted to maintain on this open-ended task. It still missed edge cases and drifted in long discussions. For everyday work I use the cheaper Neon as lead with Codex checking the evidence. I'm still testing whether that pair can reach the same design independently.

In JoeySkills, my collection of agent instructions, I separated design work from the lead's judgment calls. These are the briefs I use to make that split.

**For the designer**

> Start from the original requirements and the code before the change. Which business outcome must we restore?
>
> Show what the system still has, what was actually lost, and which workflows we can reuse.
>
> Name the mechanisms we can remove entirely. Which user-visible outcome breaks if we remove one more step?

**For the verifier**

> For each issue, give me a real entry point, the sequence of events, and the consequence a user could observe.
>
> Separate existing behavior, risks introduced by this change, and guesses that lack evidence.
>
> Estimate both the cost of leaving it alone and what we'd have to maintain after fixing it. Give that comparison to the lead.

The deadline later moved to 30 seconds and we added some cases where a job had already finished. The [acceptance runs](06-testing.md) covered the revised implementation with those changes and fixes. The original ten-second proposal gave me a direction. We still had to test what we built. I'll bring the same problem back when I try another model.

---

[Overview](README.md) · [02 Decisions](02-decisions.md)
