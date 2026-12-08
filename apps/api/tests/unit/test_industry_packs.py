from app.agents.industry import PACKS, get_pack
from app.agents.templates import get_template
from app.schemas.workflows import MAX_STEPS


def test_packs_only_reference_their_own_built_in_agents() -> None:
    assert len({p.key for p in PACKS}) == len(PACKS)
    for pack in PACKS:
        types = [a.type for a in pack.agents]
        assert len(set(types)) == len(types)
        for agent in pack.agents:
            assert get_template(agent.type) is not None
        names = [w.name for w in pack.workflows]
        assert len(set(names)) == len(names)
        for workflow in pack.workflows:
            assert 1 <= len(workflow.steps) <= MAX_STEPS
            assert all(step.agent in types for step in workflow.steps)


def test_unknown_pack() -> None:
    assert get_pack("nope") is None
