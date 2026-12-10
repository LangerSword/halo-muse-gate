from agentenv import run_episode
from agentenv.planner import PlannerPolicy
from agentenv.task_library import LONG_HORIZON_TASKS

for t in LONG_HORIZON_TASKS:
    r = run_episode(t, PlannerPolicy(t), max_turns=20)
    faults = sum(1 for s in r.steps if s.fault)
    print(f"{t.id:18} success={r.success} turns={r.turns:2} faults={faults}")
