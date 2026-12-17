from typing import List
from backend.schemas import IntentGoal, TaskNode


class MissionPlanner:
    """Decomposes a structured IntentGoal into an executable 4-node DAG."""

    def create_dag(self, intent: IntentGoal) -> List[TaskNode]:
        return [
            TaskNode(
                node_id="node_1",
                name="Specification Agent",
                agent_role="spec_architect",
                dependencies=[],
            ),
            TaskNode(
                node_id="node_2",
                name="Coder Agent",
                agent_role="python_developer",
                dependencies=["node_1"],
            ),
            TaskNode(
                node_id="node_3",
                name="Test Engineer Agent",
                agent_role="qa_tester",
                dependencies=["node_1", "node_2"],
            ),
            TaskNode(
                node_id="node_4",
                name="Explainer Agent",
                agent_role="technical_writer",
                dependencies=["node_2", "node_3"],
            ),
        ]