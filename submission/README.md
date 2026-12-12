# Submission artifacts

These are drafts of the files the Halo Competition submission needs. Copy them into
your Halo fork once `competition/setup.sh` has created your private repo.

| File | Goes to |
|---|---|
| `submission.yaml` | `competition/submission.yaml` in the fork |
| `SUBMISSION.md` | `competition/SUBMISSION.md` in the fork |
| `writeup.md` | a public HuggingFace Space (or Lovable), linked from `submission.yaml` |
| `x_post.md` | the X post, whose URL goes in `finetune.post` |

Fields marked `<...>` are yours to fill: the writeup address, the X post, the
trajectories dataset, and `base_commit` (the setup script fills that one).

## Trajectories

`scripts/package_trajectories.py` builds the archive:

```bash
python3 scripts/package_trajectories.py      # -> /tmp/trajectories.tar.gz
```

It takes this submission's session dumps and subagent transcripts, replaces every
`Authorization` value with `Bearer REDACTED`, writes a README that lists what is inside,
and refuses to produce the archive if any secret pattern matches. The result is about
1.8 MB, so it can be committed to the fork as `trajectories.tar.gz` (the rules allow an
archive under 10 MB), or uploaded to a public HuggingFace repo and linked instead.

To include a different session, pass `--session-id <id>` and `--delegations <ids...>`.
