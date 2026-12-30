"""The LangGraph workflow.

  plan phase :  planner -> architect -> END                       (then: human approves the plan)
  build phase:  develop_task* -> review <-> fix -> test <-> fix -> END   (then: human approves)

One graph, two entry points chosen from `state.phase`; the human checkpoints sit between runs
(persisted in the DB), so a server restart never loses a waiting approval.
"""

from __future__ import annotations

from functools import partial

from langgraph.graph import END, START, StateGraph

from devteam.agents import nodes
from devteam.agents.nodes import Deps
from devteam.schemas import RunState, TaskStatus


def route_entry(state: RunState) -> str:
    if state.phase == "plan":
        return "planner"
    if state.fix_context:
        return "fix"
    if state.plan and any(t.status != TaskStatus.DONE for t in state.plan.tasks):
        return "develop_task"
    return "review"


def after_develop(state: RunState) -> str:
    pending = state.plan and any(t.status != TaskStatus.DONE for t in state.plan.tasks)
    return "develop_task" if pending else "review"


def after_review(state: RunState) -> str:
    return "fix" if state.fix_context and state.fix_source == "review" else "test"


def after_test(state: RunState) -> str:
    return "fix" if state.fix_context and state.fix_source == "test" else END


def after_fix(state: RunState) -> str:
    return "test" if state.fix_source == "test" else "review"


def build_graph(deps: Deps):
    g = StateGraph(RunState)
    for name in ("planner", "architect", "develop_task", "fix", "review", "test"):
        g.add_node(name, partial(getattr(nodes, name), deps=deps))
    g.add_conditional_edges(START, route_entry, ["planner", "fix", "develop_task", "review"])
    g.add_edge("planner", "architect")
    g.add_edge("architect", END)
    g.add_conditional_edges("develop_task", after_develop, ["develop_task", "review"])
    g.add_conditional_edges("review", after_review, ["fix", "test"])
    g.add_conditional_edges("test", after_test, ["fix", END])
    g.add_conditional_edges("fix", after_fix, ["test", "review"])
    return g.compile()
