# 06 · Nine seconds without monitoring and a job that might have run twice

[English overview](README.md) · [中文版](../zh/06-testing.md)

**The lead and I pick a few business flows that must work. Codex gets to try to prove they don't.** What surprised me most was how often Codex found another vantage point and checked whether it had actually hit the moment we cared about.

Monitoring went dark for about nine seconds. When it came back, the job was running. The user eventually got a result.

I still had a question. **Did the original job keep working through those nine seconds, or did it stop, redo the work and happen to deliver only one file?**

## Write the one test I'd personally sign off on

I'm using report exports to retell the incident. The measurements came from a local simulation. We actually stopped and restarted the processes under test. A simulator supplied the underlying workload.

While we're still discussing the design, I want the test section of the spec to include an end-to-end case like this.

> **Setup** A user requests one export. The original job is processing the first batch.
>
> **Action** Restart the tracker mid-job while the backend continues working.
>
> **Expected** The original job keeps running. The restart causes no pause, resubmission or repeated work. The next step fires once. The user receives one result.

For a recovery feature, restarting is part of the happy path. I want to know the user got the job done without paying for it twice.

That's my 80/20 rule. Spend scarce human attention on a few cases that exercise the heart of the business. Whether that takes two or three cases depends on the job. Codex can work out the injection timing, where to collect evidence and which counterexamples to try.

## First comparison · Stop staring at the dead observer

Codex ran the flow once without faults and recorded the order and count of each action. Then it ran the same flow and killed the tracker partway through.

| Check | Control | Restart during execution |
| --- | ---: | ---: |
| Elapsed time | 182.1 s | 181.8 s |
| Intermediate step completed | Once | Once |
| Next step triggered | Once | Once |
| Original job | Finished | Finished |

Three tenths of a second faster. If anyone wants to claim a restart improves throughput, I suggest trying a few more.

What I wanted was evidence inside the gap. Codex found **19 observations from a surviving process, at most about half a second apart**. The samples showed continuing progress. The underlying command history showed no extra pause, cancellation or resubmission. The intermediate actions matched the control in both order and count.

When we killed that other process instead, Codex went one level deeper and checked the underlying job state and the commands the backend actually received. Reading a stale cache entry nineteen times still gives you one observation.

## Second experiment · The process is up. Is it listening?

For another run I wanted a much narrower window. What if the backend finished while nobody was listening? Could the tracker still deliver the result after it reconnected?

This was a different job. Zero marks the old process exiting. **The 4.381 seconds here and the nine seconds above came from separate runs.**

```mermaid
sequenceDiagram
    participant T as Tracker
    participant W as Worker
    participant U as User
    Note over T: 0 s · Old process exits
    Note over T: 0.265 s · New process starts
    Note over W: 1.694 s · Result saved
    Note over T: 4.381 s · Listener restored
    T->>W: Check original job
    W-->>T: Return completed result
    T->>U: Deliver once
```

A process health check would have called recovery complete at 0.265 seconds. The job finished at 1.694 seconds, with the listener still down. Having all three timestamps let us show we'd actually exercised the missed notification.

On another attempt we wanted to stop the other service just before completion. The simulator failed before we could inject the fault. Codex kept the invalid attempt on record, restored the environment and ran a fresh job. I like seeing that entry in a report. It tells me which runs don't count.

## Third comparison · The business flow passed and the log check failed

A restart while idle produced decoding errors in the logs. I was ready to blame our new recovery code. Codex added a control run with no fault injection.

| Observation window | General decoding errors | Recovery errors |
| --- | ---: | ---: |
| First restart | 2 | 0 |
| No fault injected | 4 | 0 |
| Another restart | 2 | 0 |

The errors occurred without a restart too. We didn't have enough evidence to attribute them to this change.

The report kept both verdicts. **The idle flow passed. The check for zero errors across the entire window failed.** A single green check mark would have misled me. So would blaming every error on the patch.

## I almost signed off on “all six states”

I told Neon, my lead, to cover all operating states. It listed six from the requirements. I asked which one covered the moment a job was finishing.

Checking the state definitions in the code turned up two more. Here's what they looked like in the export example.

| Easy-to-miss moment | Targeted test | Observation |
| --- | --- | --- |
| Finishing a job | We'd already restarted the tracker at this point. This time we restarted the other service | The listener came back in about six seconds and the original job finished |
| Delayed start | Confirm the countdown is underway, then restart | The countdown didn't resume. The job stayed idle and finished after a manual start |

Accepting that second outcome is a human decision. We ended up with targeted injections in eight states. We saw another state in passing and didn't target initialization or manual mode. **Injected here, observed in passing and uncovered deserve separate columns.**

The pause test raised another decision. The worker stayed paused but the UI said “Ready.” Codex kept the failing assertion in round one. I explicitly accepted the display difference. The next run used the revised criterion and still reported the discrepancy. That's [the decision I was asked to make twice in an hour](04-reviews.md).

## What did ninety-two minutes buy me?

These are elapsed times from dispatch to the final Codex report. I've replaced revision IDs with letters. The extra round used the same revision as the previous one.

| Revision | What we actually verified | Elapsed |
| --- | --- | ---: |
| A | 9 groups, 8 passed, pause partially passed | 32 min 51 s |
| B | 6 states, 11 scenarios, 10 completed jobs and 1 idle scenario. Log errors retained | 40 min 13 s |
| B follow-up | Targeted finishing and delayed start | 12 min 45 s |
| C after final simplification | Reran only the idle and mid-job restarts. Both passed | 6 min 32 s |

**The four AI assignments took 92 minutes and 21 seconds.** I could keep reading the design and code for the same feature. To measure human time saved, I'd separately track decisions, instructions, review and correction, hands-on work and rework, then compare missed cases and defects after delivery. Reading the spec while an agent runs counts once as review time.

I also need the revision labels. B's full report gave me confidence. Only the last two cases actually ran again on C. I want both facts in front of me.

## What I kept in JoeySkills · Worth running versus worth maintaining

Go ahead and run temporary experiments. Before we keep a test, tell me which regression it will catch next year and whether a cheaper layer can catch it.

We kept 26 new cases across two files, adding 764 lines. Those were tests within a service or across modules, counted separately from the simulation runs. My testing rules call multi-service end-to-end testing L4. I start with one or two essential paths there. The count alone tells me little about their value.

In [a separate prompt comparison](03-prompts.md) both groups spotted a real defect. The rate of retaining a failing assertion went from 0/3 to 3/3. **When you trim a suite, the red test may be the one you most need to keep.**

Here's the prompt I use, adapted from `testing.md` and this acceptance run.

> Write a few critical happy paths and observable expectations from the requirements. Then check the states and entry points in the source for omissions.
>
> Establish a fault-free control. Show that the fault hit the intended window. Verify actions, sequence and counts from an independent observation point.
>
> Add critical rejection, failure-handling and high-risk regression cases. Per revision, distinguish targeted injections, incidental observations and uncovered cases. Keep failure evidence.
>
> Keep one-off experiments in temporary storage. Retain reproducible tests for reachable scenarios that close important regression gaps. If the implementation violates the requirements, preserve the failing assertion and bring the decision to a human.

---

[05 Readability](05-readability.md) · [Overview](README.md)
