# 02 · Giving temporary decisions an expiration date

[English overview](README.md) · [中文版](../zh/02-decisions.md)

**When I record a decision, I write down who made it, why it made sense then, and what would make us reconsider.**

Only I can edit the original requirements. An agent can challenge a provisional call I made, but I get to reconsider it. The lead can reverse an agent's own implementation choice within its authority, provided it tells me what changed and why at handoff.

I added all this paperwork after I watched Neon go through three recommendations on the same issue.

## Delete it. Keep it. Actually, delete it.

I'll use report exports in place of the real business domain. After a restart, the tracker can pick up an ordinary export. One family of custom templates depends on context held only in memory. A restart wipes it out.

Recovery had a special filter. It consulted three data sources to identify those templates and skip them.

I asked Neon, my lead, to review the code independently, then get the rationale from Codex, which had worked on it. Here's how their reasoning changed, in paraphrase.

| Speaker | Recommendation |
| --- | --- |
| Neon on first read | Custom templates are out of scope. Delete the filter |
| Codex with background | Normal recovery can't reconstruct template context. There's a technical rationale for filtering, but I found no specific human request for it |
| Neon after hearing that | Withdraw most of the scope objection. Keep the filter and simplify the lookup |
| Neon after I asked it to revisit the requirements | Delete the filter |

The point I made at the time was that **a human decision can expire, too. If the logic has changed, does the old decision still apply?**

## A technical rationale gets you partway

Codex gave us a useful fact. The context the template needs is gone, and normal recovery can't restore it.

Two very different commitments can follow.

- We make no promise to recover custom templates in this release.
- Before every recovery, we must recognize and block every custom template.

The first defines what I'll promise. The second signs us up to maintain the classification rules for another feature.

I wanted the lead to go one step further. **Take out the filter. What exactly will ordinary recovery do wrong?** If it could deliver the wrong report, show me the path. Telling me the template can't recover doesn't answer that question.

I chose the first commitment. We removed the special filter.

## Another objection, this time with a follow-up question

I separated the requirements from the decisions we made along the way. Later that day, Codex raised another merge blocker.

In export terms, suppose the tracker has already recovered a job and the user subsequently turns off automatic delivery. A notification registered earlier might still trigger delivery. Codex wanted the recovery patch to address that.

This time Neon asked two questions before forwarding anything to me.

> If nothing restarts, how does an ordinary job behave when the user does the same thing?
>
> Did the old decision cover registering a notification before recovery, or changing a setting after recovery had already succeeded?

Codex checked the old code. The ordinary workflow behaved the same way. It withdrew the claim that this change had to fix it.

We could still decide the old behavior was wrong. We could discuss that separately without making a restart feature pay for a rewrite of the ordinary path.

The two reviews covered different issues. I'd also explicitly asked Neon to challenge Codex the second time. I saw it check which stage a decision applied to. I haven't established how often it'll catch an expired decision on its own.

## Two records and three kinds of authority

| Where it goes | What belongs there | Who can change it |
| --- | --- | --- |
| `human_req.md` | The human's original business goals and acceptance requirements | Only the human edits this file. Agents can flag conflicts |
| `boundary.md` | A limitation I provisionally accepted, why, and when to revisit it | The agent records it. Bring me a recommendation if the premise changes |
| `boundary.md` | An implementation choice an agent made and the reason for it | The lead can change it within its authority, update the record, and tell me at handoff |

**Every entry in the decision log is open to challenge. Who made the decision determines what the lead can do next.**

Here are two entries that would make sense to somebody picking up the next session.

> **Provisional human decision**　We won't guarantee recovery for custom templates or add special detection for them. We have no evidence that ordinary recovery could misdeliver a report. If a test shows misdelivery or template recovery becomes a requirement, bring me a reproduction and a recommendation.

> **Agent implementation decision**　We added a flag to track completion because we thought the old path had no queryable completion record. After confirming that the original job already had a reliable record, the lead dropped the flag and reused the record. Include the evidence and retest results at handoff.

The second entry illustrates the format. Write down only “approved” and the next person will have no idea what anyone approved.

## What I kept in JoeySkills

I wrote the lead's instructions in `ceo.md`, later renamed `leader.md`. Here's one line in translation.

> Assess the evidence independently. Challenge expert opinions and past decisions.

The rule for `boundary.md` calls for the source, decision, reasoning, impact, and conditions under which it applies. Here's the reusable version with the permissions and reporting duties spelled out.

> When someone says “we already decided,” find out who made that call, why, and whether the premise still holds.
>
> To reopen a provisional human decision, tell me what changed, give me a recommendation, and wait for my call.
>
> You may reverse an agent's own decisions within your authority. Update the log and list the changes and reasons at handoff.
>
> Never edit my original requirements for me or lower the acceptance bar by rewriting the decision log.

My test for whether the lead is doing its job is simple. **What new evidence do you have that might change my mind?**

---

[01 Design](01-design.md) · [Overview](README.md) · [03 Prompt experiments](03-prompts.md)
