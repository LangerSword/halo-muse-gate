# The X post (required on a post-training track: its URL goes in `finetune.post`)

Written with Prose (Slashy) from the raw notes, in the viral technical-post shape:
blunt hook, concrete turn, one hard number, no hashtags, no emoji. Attach one image: the
results table, or a frame of the fault log.

## Short version (post this one)

I trained an agent that can only fail. Then I scored it on the outcome.

30B Muse Glimmer in Halo, LoRA post-trained. Fault in every episode, held-out. Base: 0/42. Adapter: 32/42 (76%), p<0.001. No LLM judge. QuixBugs: 0/28 to 10/28.

https://huggingface.co/spaces/langersword/halo-muse-writeup

## Long version (a long post or an X Article)

I thought my agent could recover from tool errors, but my test was too nice to it. The
flag that everyone uses is ignored by the proxy now, so the request went to the primary
and the 200 I got back meant nothing.

So I made an environment where the failure is forced: writes that get refused, timeouts,
tool output that gets cut off, 429s. It's deterministic and replayable, and it only looks
at the end state (the tests for the task pass and the test files that are protected
haven't changed), never a judge.

Then I post-trained Muse Glimmer 30B with LoRA in Halo (White Circle's framework), on
trajectories where it fails first, sees the error, and then fixes the code. On a held-out
repo with a fault injected into every episode, 14 tasks x 3 seeds: the base model
recovered in 0 of 42 episodes. The adapter got 32 of 42 (76%). McNemar p < 0.001. It held
on a second held-out repo, at 62.5%.

It's not just my tasks. On QuixBugs, an external benchmark, 28 programs: 0/28 for the
base, 10/28 for the adapter. It's a small set of tasks that I made, and I only tried one
model family. On tasks taken from a real repo it was a wash (0/2 vs 0/2), and six other
configurations all plateaued at 10-12 of 28, so this isn't a leaderboard result. But the
agent now sees what went wrong and tries again.

Writeup: https://huggingface.co/spaces/langersword/halo-muse-writeup

Code: https://github.com/LangerSword/halo-muse-gate
