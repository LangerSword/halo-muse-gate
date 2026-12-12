# The X post (required on a post-training track: its URL goes in `finetune.post`)

Keep it short, one idea, no hashtags. Attach one image: the results table, or a frame of
the fault log.

---

my agent's fallback test passed. it tested nothing.

turns out the flag everyone sends is ignored by the proxy now, so the request just went
to the primary and I got a 200 that proved nothing.

so I stopped trusting the 200 and built an environment that forces the failure: refused
writes, timeouts, truncated tool output. then I graded the end state, not the answer.

then post-trained Muse Glimmer 30B in Halo on trajectories that fail first, read the
error, and only then fix the code.

held-out tasks, a fault in every episode:
base model 0/42 recovered. adapter 32/42.

writeup + code: <link>

---

Alternative, shorter:

---

I thought my agent recovered from tool errors. it didn't, my test was just too polite.

so: force the fault, grade the end state, and train on the trajectories that fail first
and fix second.

Muse Glimmer 30B + LoRA in Halo: 0/42 -> 32/42 recovered on held-out tasks.

writeup: <link>
