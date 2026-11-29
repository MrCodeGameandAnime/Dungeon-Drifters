from pathlib import Path


APP_ROOT = Path(__file__).resolve().parents[1] / "src" / "app"


WORKFLOW_MODULES = (
    "game/overworld_route_settlement.py",
    "game/overworld_hub_workflow.py",
    "game/overworld_equipment_workflow.py",
    "game/overworld_story_discovery_workflow.py",
)


def test_overworld_workflows_are_separate_from_the_session_controller():
    for relative_path in WORKFLOW_MODULES:
        source = (APP_ROOT / relative_path).read_text(encoding="utf-8")
        assert "OverworldSession" not in source
        assert "app.game.overworld_session" not in source


def test_session_remains_the_only_overworld_orchestration_entrypoint():
    source = (APP_ROOT / "game" / "overworld_session.py").read_text(
        encoding="utf-8"
    )

    assert "def submit(self, session_input" in source
    assert "def current_view(self)" in source
    assert "RouteSettlementWorkflow" in source
    assert "HubWorkflow" in source
    assert "EquipmentWorkflow" in source
    assert "StoryDiscoveryWorkflow" in source
