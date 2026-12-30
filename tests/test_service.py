import pytest

from devteam.agents.graph import build_graph
from devteam.agents.nodes import Deps
from devteam.demo import DemoLLM
from devteam.errors import ConflictError, NotFoundError, ValidationError
from devteam.sandbox import SubprocessSandbox
from devteam.schemas import Plan, RunState, Task

REQ = "Build an inventory management system"


def test_plan_phase_waits_for_approval(svc):
    run = svc.create_run(REQ)
    assert run.status == "awaiting_plan_approval"
    assert run.tasks_total == 4 and run.tasks_done == 0
    assert run.state.architecture and not run.state.files


def test_full_flow_with_review_and_test_loops(svc):
    run = svc.approve_plan(svc.create_run(REQ).id)
    assert run.status == "awaiting_final_approval"
    st = run.state
    assert run.tasks_done == 4
    # Bug A: reviewer rejected first, approved after the fix
    assert [r.approved for r in st.reviews] == [False, True]
    # Bug B: real pytest run failed once, passed after the fix
    assert [t.passed for t in st.test_runs] == [False, True]
    assert "<= i.reorder_level" in st.files["inventory/service.py"]
    assert "insufficient stock" in st.files["inventory/service.py"]
    assert "tests/test_inventory.py" in st.files
    assert svc.approve_final(run.id).status == "completed"


def test_revise_plan_replans(svc):
    run = svc.create_run(REQ)
    run = svc.revise_plan(run.id, "Add a CSV export task")
    assert run.status == "awaiting_plan_approval" and run.phase == "plan"
    msgs = [e.message for e in svc.events(run.id)]
    assert any("Requested plan changes" in m for m in msgs)


def test_request_changes_triggers_fix_and_retest(svc):
    run = svc.approve_plan(svc.create_run(REQ).id)
    before = len(run.state.test_runs)
    run = svc.request_changes(run.id, "Please also validate SKU format")
    assert run.status == "awaiting_final_approval"
    assert len(run.state.test_runs) > before
    kinds = [(e.agent, e.kind) for e in svc.events(run.id)]
    assert ("human", "decision") in kinds and ("developer", "fix") in kinds


def test_reject_and_state_machine_guards(svc):
    run = svc.create_run(REQ)
    with pytest.raises(ConflictError):
        svc.approve_final(run.id)  # not at the final checkpoint
    with pytest.raises(ConflictError):
        svc.publish(run.id, None)  # type: ignore[arg-type]
    assert svc.reject(run.id).status == "rejected"
    with pytest.raises(ConflictError):
        svc.approve_plan(run.id)


def test_validation_and_not_found(svc):
    with pytest.raises(ValidationError):
        svc.create_run("short")
    with pytest.raises(NotFoundError):
        svc.get_run(999)
    run = svc.create_run(REQ)
    with pytest.raises(NotFoundError):
        svc.read_file(run.id, "missing.py")


def test_events_are_incremental(svc):
    run = svc.create_run(REQ)
    all_events = svc.events(run.id)
    assert all_events[0].message == "Run created"
    assert svc.events(run.id, after=all_events[-1].id) == []
    assert len(svc.events(run.id, after=all_events[0].id)) == len(all_events) - 1


def test_zip_export_and_file_read(svc):
    run = svc.approve_plan(svc.create_run(REQ).id)
    import io
    import zipfile

    z = zipfile.ZipFile(io.BytesIO(svc.export_zip(run.id)))
    assert "inventory/service.py" in z.namelist()
    assert "class InventoryService" in svc.read_file(run.id, "inventory/service.py")


def test_failed_run_can_be_retried(svc, settings):
    class Boom:
        def with_structured_output(self, schema):
            raise RuntimeError("model unavailable")

    svc._llm = Boom()
    run = svc.create_run(REQ)
    assert run.status == "failed" and "model unavailable" in run.error
    svc._llm = DemoLLM()
    assert svc.retry(run.id).status == "awaiting_plan_approval"


def test_recover_interrupted(svc):
    run = svc.create_run(REQ)
    svc._set(run.id, status="running")
    assert svc.recover_interrupted() == 1
    r = svc.get_run(run.id)
    assert r.status == "failed" and "restart" in r.error


def test_review_loop_is_bounded(settings):
    """A reviewer that never approves must not loop forever."""
    from devteam.schemas import Issue, Review

    class Never(DemoLLM):
        def with_structured_output(self, schema):
            inner = super().with_structured_output(schema)
            if schema is not Review:
                return inner

            class R:
                def invoke(self, *_a, **_k):
                    return Review(approved=False, score=3, issues=[Issue(description="nope")])

            return R()

    deps = Deps(Never(), SubprocessSandbox(settings), settings, lambda *a, **k: None)
    g = build_graph(deps)
    plan = Plan(summary="s", tasks=[Task(id="T1", title="t", description="d")])
    state = RunState(requirement=REQ, phase="build", plan=plan)
    out = RunState.model_validate(g.invoke(state))
    assert out.review_rounds == settings.max_review_rounds
    assert len(out.reviews) == settings.max_review_rounds + 1
