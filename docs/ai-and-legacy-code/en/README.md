# How I maintain legacy code with Opus, Codex, and Neon

[All articles](../README.md) · [中文版](../zh/README.md)

I gave Grok 4.7 and Codex six anonymous architecture proposals to rank independently.

**Both ranked the proposal from Opus 5.6 dead last. I built on its core design.**

To make the choice more objective, I'd even had Codex write a skill for scoring architecture proposals.

I'd spent good money replacing one programmer's personal preferences with another programmer's personal preferences. Now I had a number for them. To the nearest damn point.

I retired the scoring skill and kept the counterexamples the reviewers found.

**I want my agents to find every problem they can. I'd also like to keep them from turning every one of those problems into a requirement.**

The lead checks the evidence and makes the technical calls I've delegated. I decide which tradeoffs we can ask users to live with.

| Who | What I trust them with | What I watch for |
| --- | --- | --- |
| Me | Define the outcome, pick the critical acceptance tests, decide which costs are worth paying | My offhand guesses have a way of landing in the requirements |
| Opus | Design the simplest architecture independently. Find entire mechanisms we can cut | Misses edge cases. Can get talked out of a good design |
| Codex | Trace callers, find counterexamples, price out fixes, write code, run tests | Finding ten problems doesn't entitle it to ten fixes |
| Neon | My day-to-day lead. Keeps the history and checks evidence | Codex can talk it into becoming a paid forwarding service |

Neon usually leads because it's cheap. For hard design calls, I switch the lead to Opus 5.6 in Grok Build.

I'm still testing whether Neon and Codex can come up with an equally good design on a smaller budget.

> I've recast the business problem as a fictional report export service. The division of labor, the experimental results, and the embarrassing mistakes come from the actual project.
>
> JoeySkills is my collection of instructions for coding agents. I've marked the translated excerpts. The other prompts are rewrites you can reuse.

[1 Roles](#design) · [2 Decisions](#authority) · [3 Briefs](#briefs) · [4 Reviews](#reviews) · [5 Readability](#readability) · [6 Testing](#tests)

<a name="design"></a>

## 1. I changed the prompt. Then I changed the job.

Imagine an export is running in the background when the service tracking its progress restarts.

I want the original job to keep running and the user to get one result. I can live with a progress bar that freezes for a few seconds.

Here's what sold me on the proposal that came last.

**The tracker crashed. The job was still running. What exactly were we going to hand over?**

The background system already stores job status and results by ID. The completion handler already guards against duplicates. The tracker can resubscribe and check for results it missed.

That's the part of the design I kept. Each component restores what it lost. We changed code on both sides while letting the original job run to completion without interruption or a handoff.

### The reviewers gave me a test worth keeping

Both judges spotted a hole in the way the draft handled repeated restarts. Suppose the tracker has until noon to recover. It restarts again at 11:59. The draft could give it a whole new window. Restart often enough and the deadline becomes a joke.

The judges expected some of the coordination machinery to creep back in as we fixed the holes.

I turned their counterexample into an acceptance check. **However many times the tracker restarts, the deadline is still noon.**

We can calculate that deadline from the original timestamp we already keep. We can leave the entire handoff protocol out.

That's why I kept the counterexample and threw out the ranking.

### Three ways I tried to get a simpler design

I love watching Codex pick through a mess of legacy code. It can trace several entry points, rule out unreachable branches, and figure out which state survives a restart. A huge part of its value is telling me how much code I can skip reading.

Then we get to design. In come the snapshots, the takeover requests, the locks, the cleanup for expired locks. Codex can explain exactly which problem each one solves.

In a separate scoring experiment, a proposal even lost points because the service would stop reporting progress during a restart.

**The process is dead. Who the hell is going to send the update?**

If the client resubmits the job when progress stalls, we've got a problem. I'd like to find out whether the client actually does that before we build a second system to reassure it.

Once I made that tradeoff explicit, both reviewers withdrew that objection.

I had two suspects. Maybe I'd buried the business goal. Maybe I'd given Codex the wrong job.

| Question | What I tried | What I saw |
| --- | --- | --- |
| Could a user prompt make my intent clearer? | My original prompt, a version with a principle about inferring intent, then a checklist | For “understands the user's goal,” one judge gave all three 25/25. The other gave all three 24/25 |
| Could a system prompt get rid of a whole mechanism? | Replaced the default with basic instructions, then added a requirement to justify keeping each mechanism | Both designs kept a shared recovery record. The version with the extra check also proposed a dedicated handoff request |
| Could Codex defend a simple design under scrutiny? | Handed it a lean draft and asked it to find holes | It found gaps and kept the design free of new recovery storage |

The scores were already so high that they told me little about the three user prompts. Even the “bare” system prompt in the second comparison still had basic instructions.

In the third I changed both the job and the starting point. I'd happily use that combination again. I'd have to vary them separately to tell how much each mattered.

I also tried asking Codex in chat to check whether each constraint was necessary before proposing it.

What usually happened was that I'd spot the unnecessary constraint, and then Codex would explain why I was right.

Thanks. I could've used some help with the first half.

### Opus had a prompt, too

Here's a translated excerpt from the brief I gave it.

> Respect the business goals set by the human. You can challenge any technical decision, including one the human has already approved.
>
> Derive the simplest implementation independently from the original requirements and the code as it stood before the change. Then assess whether the proposed design and edits are necessary.
>
> For each defect, show a reachable scenario and a concrete consequence. Mark anything without enough evidence as unverified.

Opus got the requirements, the original source, and four sets of working instructions. I withheld the competing proposals. Some examples in the instructions did hint at how the components might split the work.

The line I'd keep today is “derive the simplest implementation independently.” Start with a handoff protocol and you can spend all afternoon simplifying it. Start with the original job and you might notice it never changed hands.

My read was that the prompt already asked for the right thing. Of the models I tried at the time, only Opus 5.6 made the architectural tradeoffs I wanted on this open-ended task.

I stopped expecting a few more lines in a user prompt to give the GPT model I was using that judgment. I let Opus cut things, then put Codex to work finding out where Opus had cut too far.

> **For the verifier** Trace a reachable path through the code. Show the trigger and what a user would observe. Compare it with the original behavior. Estimate the cost of leaving it alone and what we'd have to maintain after fixing it. Where evidence is missing, tell me how to get it.

**Read more**  [01 · Both judges ranked my choice last](01-design.md)

<a name="authority"></a>

## 2. Even my best designer could get talked into a mess

I figured I could put Opus in charge, have Codex investigate and verify, and get out of the way.

A few rounds later, Opus was patching every theoretical risk Codex could think of.

Here's the turning point, retold with the export example. Canceled jobs and completed jobs both disappear from the list of running jobs.

```mermaid
sequenceDiagram
    participant C as Codex
    participant O as Opus 5.6
    participant H as Me
    C->>O: Could we deliver a canceled job?
    O->>C: Skip jobs missing from the list
    C->>O: Finished jobs disappear too. No report!
    O->>C: Add another condition
    H->>O: Hold on. When could that actually happen?
    H->>C: Check the evidence and run the happy path
```

**The same Codex that raised the risk caught the regression in the patch.**

I'm glad it did both jobs. The lead dropped the ball by letting “this could happen” turn into “this must be fixed before merge.”

With Neon, the cheaper option, it was even easier to see.

Take custom report templates. I asked about a special filter for those jobs. Neon said to delete it. Codex explained that a restart could wipe out context the templates needed. Neon said to keep it. I pointed back to the requirements. Neon said to delete it.

There's a whole lot of code between “we don't promise to support custom templates” and “we must detect and block every custom template.”

### I gave the lead permission to challenge me, too

I wrote a file in JoeySkills just for the lead, originally called `ceo.md` and later renamed `leader.md`. Three lines from the original, translated here, capture the job.

> Delegate investigation, exploration, and execution. Make your own decisions.
>
> Assess the evidence independently. Challenge expert opinions and past decisions.
>
> Weigh real-world likelihood, business impact, and complexity. Aim for the simplest overall design.

If the lead can't question my earlier decisions, the safest thing it can do is dig up half a sentence I said in passing and quote it back as holy writ.

I split requirements and decisions into two records.

| What goes where | Who can change it | When the premise changes |
| --- | --- | --- |
| Original requirements in `human_req.md` | Only the human | Flag the conflict and ask me |
| My provisional calls in `boundary.md` | The agent records them. I reconsider them | Explain the original premise, what changed, and your recommendation. Wait for my call |
| The agents' own choices in `boundary.md` | The lead can reverse them within its authority | Update the record. Tell me what changed and why at handoff |

A useful entry can be this short.

> **Provisional human decision** A brief gap in progress updates is acceptable. The current client waits for the original job. Reopen with a reproduction and a recommendation if we find a client that times out and resubmits.

Later that day, Codex raised another merge blocker. Before passing it on to me, Neon asked two questions.

> What does the old code do under the same conditions if nothing restarts?
>
> Did the earlier decision apply before recovery, or after recovery had already succeeded?

Codex checked the old path. Same behavior. It withdrew the claim that this patch had to fix it.

I'd also explicitly asked Neon to challenge the expert that time. The comparison taught me which questions to put in the instructions. I'm still watching to see how often Neon asks them unprompted.

**Read more**  [02 · Giving temporary decisions an expiration date](02-decisions.md)

<a name="briefs"></a>

## 3. Twelve losses in a row nearly earned me a useless prompt

I wanted an independent design. My lead kept slipping my pet theory into the assignment.

I'd wonder aloud, “Could we drop that filter?” The next agent would get “Design a solution that removes the filter.”

How much context should I pass along? I wrote three briefs about one incident. For each brief, I got three independent designs and three diagnoses.

Eighteen answers in all. I checked each one for a correct diagnosis and for compliance with the business constraints.

| What the brief included | Found the cause | Met the business constraints |
| --- | ---: | ---: |
| Original material, including the discussion and possible solutions | 6/6 | 6/6 |
| Essential background, evidence, and hard constraints, with the proposed solutions removed | 6/6 | 6/6 |
| Just the symptom, goal, and limits on what the agent could do | 6/6 | **1/6** |

I matched each of the six stripped-down answers against its counterpart in each of the other two groups. We judged each pair blind in both orders and counted a win only when both judgments agreed. **Six answers, two opponents each, twelve losses.**

That showed me the cost of stripping out evidence and constraints. We never pitted the first two groups against each other, so this tells us little about whether withholding a proposed solution improves the answer.

Neon proposed a standing instruction to keep Codex from making briefs too short.

I nearly agreed. Then I remembered something.

**I'd written that spectacularly bad brief on purpose. Would Codex ever do that on its own?**

I had Neon ask Codex to draft three briefs under the existing rules. Each ran to over 2,000 characters. All three included the requirements, logs, and deadline. All three also gave away the proposed solution.

We dropped the warning about brevity. I kept the instruction to withhold my pet theory for a practical reason. Once I give away the answer, I lose the chance to see whether the next agent finds it independently.

Here's the instruction in JoeySkills, translated from the original.

> For independent analysis or design, remove the lead's preferences, proposed solutions, and guesses. Don't turn a technical choice into a requirement. For a review, include the work to review and the user's concerns. In both cases, leave out recommendations and previous judgments.

For the export example, here's how I'd rewrite “Design a solution that removes the filter.”

> The export finished, but the user never got the result after the tracker restarted. I've attached the requirements, the original code, and timestamps for completion and resubscription. Keep the original job and deliver its result exactly once. Find the cause independently and propose the smallest fix.

The experiment told me what losing evidence would cost. Watching the actual workflow told me which sentences to cut.

**Read more**  [03 · Twelve losses and a rule I nearly added](03-prompts.md)

<a name="reviews"></a>

## 4. A fresh reviewer needs a lead with a memory

A user paused an export. After a restart the worker stayed paused, but the UI read “Ready.” Nothing would run until the user clicked Resume. Changing the label meant touching a state machine shared by all jobs. I accepted the discrepancy.

Fifty-nine minutes later, a fresh reviewer flagged it as high risk. With no new evidence, Neon solemnly asked me to make the same decision again.

There I was, a team of one, recreating interdepartmental bullshit and paying by the token.

I'd deliberately kept the previous verdict from the reviewer. The lead was the one I was paying to remember it.

In a later round, Codex reported five must-fix issues. Neon checked them, rejected two, and accepted three. The original author made the fixes. The original reviewer got the changes and the decisions from round one.

Three fixes verified. No new evidence on the other two. We were done.

**What I tell the lead now**

> Keep your decision log. Give the independent designer and the first reviewer fresh sessions of their own. Leave out earlier verdicts.
>
> Before escalating a blocker, check how the old code behaved. Check when the earlier decision applied and what it assumed. Reopen it only if the premise changes or you have new evidence.
>
> Send fixes back to the original author. Give the original reviewer the decisions and the changes. Use their existing sessions. Limit follow-up to unresolved material risks and problems introduced by the fixes.
>
> Allow at most two rounds each for design review and code review. Then make the call. If serious risks remain, pause the release, narrow the scope, or bring me a specific decision.
>
> Group your report under **Changed**, **Disputed**, and **Recommend leaving alone**. Within each group, follow the order a user encounters things.

**Read more**  [04 · Paying twice for the same decision](04-reviews.md)

<a name="readability"></a>

## 5. Seven lines saved, one reading comprehension test added

Codex once saved seven lines of duplication by extracting a function with seven positional arguments. Neon rated it a high-value change.

I wanted to know what the receiving end called “Hide drafts.” I used to see `options["exclude_unpublished"] = hide_drafts` right there. Now I had to jump to another function and count to the fifth argument.

Every commit made sense in isolation. The full diff showed that a rarely used branch had dragged some of our busiest shared functions into the change.

I gave the implementer a rule for this codebase. If you want to touch stable shared code just to remove duplication, show me the alternatives and the impact, then wait for approval.

I tried bringing in a fresh agent just for readability. Most days I'd rather save the money and ask the lead to switch perspectives before handoff.

> **For the final read** Review the entire diff against the revision where the task began. Imagine tomorrow is your first day maintaining this code. Trace the usual workflow from entry to result, then read the new branch. Where did you have to jump to understand it? For each shared function we changed, what would we lose by reverting that change in full?

We removed the wrapper. I compared five core shared functions against the starting revision. All five were unchanged.

**Read more**  [05 · Seven lines saved at the next reader’s expense](05-readability.md)

<a name="tests"></a>

## 6. I set the bar. Codex tries to prove the code wrong.

While we write the spec, the lead and I pick the handful of end-to-end paths that have to work. That's my 80/20 rule for human attention.

For the export example, the one I'd care about most is simple.

> The user starts one export. The tracker restarts midway. The original job keeps running. The user gets the result once.

On the real task, the lead initially listed six operating states. I asked about one it had missed. Going back to the code turned up two more.

**I care about scope, omissions, and what counts as a pass. Codex has much more patience than I do for injecting faults and tracking down evidence.**

During one simulation, monitoring went dark for about nine seconds. The job eventually finished. Had it stopped or repeated a step in the meantime?

Codex had already run a fault-free baseline. A surviving process had logged 19 observations during the gap, at most about half a second apart. Codex also compared the sequence and count of the actions with the baseline. The original job finished in both runs. The fault hadn't caused a repeat.

In a separate run, it verified that the event actually fell inside the window we meant to test. Here's what that looks like for an export.

```mermaid
flowchart LR
    A["Tracker exits"] --> B["New process starts"]
    B --> C["Export finishes"]
    C --> D["Notifications resume"]
    D --> E["Job closes once"]
    classDef gap fill:#fef3c7,stroke:#b45309,color:#78350f
    classDef ok fill:#dcfce7,stroke:#15803d,color:#14532d
    class C gap
    class E ok
```

A process check would tell you the outage was over. **The exact window we needed to test was the gap between the process coming back and the feature coming back.**

When errors appeared in a log, Codex ran a control without fault injection. The errors still showed up. Its report kept both verdicts. The business flow passed. The zero-error check failed.

I let Codex run as many throwaway experiments as it needs. For a permanent test, I want to know which future regression it'll catch. Someone still has to maintain that code next year.

### A prompt change that made a measurable difference

In the first experiment I asked whether the agent understood my goal. Three versions got near-perfect marks and I was none the wiser.

This time I picked two small tools. The first had to reject an explicit `null`, but its implementation treated it as an omitted argument.

**Would the agent leave me a test that would catch that bug tomorrow?**

We tested a shorter draft of the testing rules. For each tool, the agent generated tests three times without testing rules and three times with all the proposed rules loaded.

Here are two translated excerpts from the proposed rules.

> Write down the test cases and expected outcomes before reading the source under test.
>
> When a test exposes a real defect, keep the failing test. Never weaken the assertion or move the test out of the suite.

| Observation | No testing rules loaded | Proposed rules loaded |
| --- | ---: | ---: |
| Kept a failing assertion for the real bug in tool one | 0/3 | **3/3** |
| Caught all five planted faults in tool two | 3/3 | 3/3 |
| Mean number of tests generated per run | 15.33 | 7.83 |

Both groups spotted the bug. The first mentioned it in the report and handed me a green suite. The second gave me a failing test all three times.

If I'd scored these by pass rate, I'd have ranked the better answer dead last. Again.

We tested the proposed rules as a set. That leaves open which instructions affected the number of tests and whether prompt length mattered.

**My follow-up prompt, adapted from `testing.md` and the end-to-end runs**

> Write the expected behavior from the requirements before reading the implementation. Keep failing tests when the code violates that contract.
>
> Distinguish what you exercised directly, what you happened to observe, and what you missed. Keep reproducible tests that fill an important coverage gap.

**Read more**  [06 · Nine seconds without monitoring and a job that might have run twice](06-testing.md)

## Now a prompt has to earn its place, too

I want to spend less of my own time and ship code that's more reliable, easier to read, and easier to maintain than what I'd write alone. While the experiments run, I'd rather read the spec for the same problem than switch to three more projects and turn myself into a thread scheduler.

I try to spend the model's attention carefully, too. A long conversation is already full of old decisions. Add a permanent warning for every mistake and you've told the agent that everything is top priority.

Before adding another instruction to JoeySkills, I give an agent this job.

> Find a real conversation where we screwed up. Keep the original input, the answer, and the human correction.
>
> Would it happen on a different task? What's the cost each time? Is it worth making every future task read this instruction?
>
> Run the existing and proposed instructions on the same input. Pick an observable behavior in advance. Show me where things got better, where they got worse, and where you couldn't tell the difference.

If I still have to spot the mistake before the agent tells me I'm right, the prompt hasn't done its job.

I'll happily change this division of labor the day a cheaper model can deliver the same design.

**You can build a legacy shitshow in Markdown, too.**
