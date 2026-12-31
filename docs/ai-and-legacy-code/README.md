# 用 AI 维护老系统 · Maintaining legacy code with AI

**[中文总览](zh/README.md)　·　[English overview](en/README.md)**

**中文故事版**　[我一个人，带着几个 AI，居然也搞起了跨部门扯皮](zh/story.md)

我让 Opus 做减法，让 Codex 找反例，让 Neon 核对证据。至于什么值得改，我得自己拿主意。

I asked Opus what we could cut, Codex what could break, and Neon what the evidence supported. I still had to decide what was worth fixing.

| # | 中文详文 | In English |
| --- | --- | --- |
| 01 | [两位评委都把我选的架构排在最后](zh/01-design.md) | [Both judges ranked my choice last](en/01-design.md) |
| 02 | [别让一次临时拍板变成永久需求](zh/02-decisions.md) | [Giving temporary decisions an expiration date](en/02-decisions.md) |
| 03 | [十二场盲评全输，我差点加错了提示词](zh/03-prompts.md) | [Twelve losses and a rule I nearly added](en/03-prompts.md) |
| 04 | [一小时前拍过板，为什么还要再问一次](zh/04-reviews.md) | [Paying twice for the same decision](en/04-reviews.md) |
| 05 | [为了省七行代码，读者多走了多远](zh/05-readability.md) | [Seven lines saved at the next reader’s expense](en/05-readability.md) |
| 06 | [监控断了九秒，谁能证明任务没重跑](zh/06-testing.md) | [Nine seconds without monitoring and a job that might have run twice](en/06-testing.md) |

报表导出是为公开分享改写的案例。实验数字来自原始记录，业务场景、代码和图示都已脱敏。

The export service is a fictional stand-in. The experiments and their results come from my working notes. The business examples, code, and diagrams have been adapted for publication.
