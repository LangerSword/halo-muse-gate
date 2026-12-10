# 60-second demo script

For the submission video. One number, one failure, one recovery. Keep it under a minute.

| Time | On screen | Say |
|---|---|---|
| 0:00-0:06 | `REPORT.md` title | "I post-trained a 30B model to do one thing: recover when a tool call fails." |
| 0:06-0:18 | terminal: `python3 demo.py` | "An agent gets a tool error. Most models stop, or repeat the same call. This harness measures that exactly." |
| 0:18-0:32 | the fault log, then a red `429` / timeout | "Every episode has a forced fault: the write is refused, the test run times out. The grader checks the end state, not the transcript." |
| 0:32-0:45 | the results table | "Base model: zero of forty-two episodes recovered. Post-trained: thirty-two. Paired test, p under 0.001." |
| 0:45-0:54 | `gitone` real-repo result | "On a real repository it was a wash, and the report says so." |
| 0:54-1:00 | repo URL | "The code, the data and every number are in the repo. Halo and Muse Glimmer, Apache-2.0." |

Rules: say the number you can defend (`32/42`, not "nearly perfect"), do not read the
script, and keep the honest line at 0:45. It is the part that makes the rest believable.
