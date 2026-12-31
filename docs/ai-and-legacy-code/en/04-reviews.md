# 04 · Paying twice for the same decision

[English overview](README.md) · [中文版](../zh/04-reviews.md)

**Start a fresh session for the first review. Send fixes back to the author and verification back to the reviewer. Put one lead in charge of remembering decisions and ending the review.** Switching agents doesn't reset the count. If serious risks remain at the limit, pause, narrow the scope or ask a human to decide.

## Two very different ways to handle the same report

A restart must never resume paused work on its own. In the report export example, the worker stayed paused but the UI said “Ready.” Nothing moved until the user clicked Resume.

I accepted the discrepancy. Getting the label back to “Paused” meant changing a state machine shared by ordinary jobs. I didn't want to pay that price.

**Fifty-nine minutes later**, a fresh reviewer reported a high-risk issue. Guess what the UI said.

Neon handed me the same two options again.

That very report included a second high-risk finding. If the backend never republished the empty list of running jobs after reconnecting, the tracker might wait forever for a sign of completion.

This time Neon dug up the previous night's logs. In that simulation the backend had published the state again about half a second after reconnecting. The suspected failure hadn't occurred in the environment we tested. Neon attached the evidence and moved on.

The lead already had enough information to handle both. One cost me another decision. The other cost Neon a lookup.

## I want a fresh pair of eyes and a lead with a memory

I deliberately kept the first reviewer independent. Finding the display issue again told me it was visible. Telling the reviewer I'd accepted it up front might have discouraged them from finding a consequence I'd missed.

Once the report lands, the lead has a different job.

| Stage | Who gets it | What travels with the task |
| --- | --- | --- |
| Independent design | Fresh session | Requirements, essential background, hard constraints and evidence. Leave out proposed fixes and the lead's preferences |
| First review | Fresh session | Design or code, baseline and user concerns. Leave out endorsements and earlier verdicts |
| Fixes | Original author, same session | Accepted findings, rationale and acceptance criteria |
| Follow-up | Original reviewer, same session | Earlier decisions, actual changes and test results. Check unresolved material risks and problems introduced by the fixes |

“Paused jobs must stay paused” is a requirement. The reviewer needs that. “The last reviewer loved this design” can stay with the lead.

## What happened to all five blockers

On a later task Codex reported five blockers. Neon checked them, accepted three and rejected two. After the fixes we sent the first reviewer this instruction, translated here. **“Leave settled decisions closed unless you have new evidence.”**

Here's what that looked like in the export example.

| Initial finding | What the lead established or changed | Follow-up |
| --- | --- | --- |
| Restore the listener even with automatic delivery disabled | Distinguishing a deliberate opt-out from stale settings would touch shared logic. Keep the existing boundary | No new evidence. Closed |
| A background thread at startup lacks approval | The approved design already covered it | No new evidence. Closed |
| No positive test for accepting a new job during recovery | Added the test | Passed |
| The paused-job test claimed an empty running list but never emptied it | Fixed the setup and ran it again | Passed |
| An async timeout gave no clue where the test stalled | Added diagnostics | Passed |

No new blockers came up. Three fixes verified, two objections closed. We could ship.

The two reviews concerned different work and had different inputs. What I could verify was that neither rejected item found its way back into the fix list. More importantly, I finally knew when the meeting could end.

## Would I reopen a case over twenty milliseconds?

Absolutely, if something new happened in those twenty milliseconds.

In another test the service polled for the latest state every 50 milliseconds. This version allowed 30 seconds for recovery. A reviewer pointed out that a final update could land between the last poll and the deadline. We added a final read and confirmed it could catch a single update.

An independent test then showed us this sequence.

| Time relative to the deadline | Event |
| ---: | --- |
| 8 ms before | The first valid update was available in time |
| 12 ms after | A second update overwrote the first |
| 17 ms after | The recovery thread woke up, saw only the late update and timed out |

The test used a real thread and system clock with simulated arrivals. It demonstrated an overwrite. It told us nothing about how often that timing occurs in the field.

The lead reopened the finding, weighed the cost of changing the shared subscription logic, documented the residual risk and continued end-to-end testing.

**Reopening a decision and paying for a fix are two separate calls.**

## Set the stopping conditions before the first review

```mermaid
flowchart TB
    A["Lead checks the finding"] -->|Decision still holds| D["Cite it and close"]
    A -->|New issue, evidence or premise| E["Check baseline, impact and cost"]
    E -->|No more work needed| G["Record outcome and close"]
    E -->|Risk still open| H["Check remaining rounds"]
    H -->|Review left| I["Original author fixes, original reviewer verifies"]
    H -->|At the limit| J["Lead decides, pauses, narrows scope or escalates"]
    classDef done fill:#dcfce7,stroke:#15803d,color:#14532d
    class D,G done
```

For previous human decisions I expect the lead to bring the changed premise back to me. See [02 Decisions](02-decisions.md). I want the report in three groups, **Changed**, **Disputed**, and **Recommend leaving alone**. Within each group, follow the business flow. Please spare me the job of reconstructing it from five chat histories.

## Two rules I kept in JoeySkills

Translated from the lead's instructions.

> Count rounds per activity across the same task. Changing tools, people or sessions never resets the count. Allow up to two design reviews, two code reviews and one simplification pass. Recheck only unresolved high and medium risks and issues introduced directly by the fixes. At the limit, make a decision.

> Leave closed issues alone unless there is new evidence.

Two rounds was my budget for this task. Pick a different one if the stakes warrant it. **Reaching the limit means someone owes a decision.** An unresolved serious risk can't pass acceptance just because the counter ran out.

---

[03 Prompt experiments](03-prompts.md) · [Overview](README.md) · [05 Readability](05-readability.md)
