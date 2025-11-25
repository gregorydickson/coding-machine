"""
Task dependency resolution and scheduling for autonomous coding agent.

Implements topological sorting using Kahn's algorithm to resolve task dependencies
and detect circular dependencies.
"""

import logging
from collections import defaultdict, deque
from typing import Dict, List, Optional, Set, Tuple

from src.agent.models import Task

logger = logging.getLogger(__name__)


class CircularDependencyError(Exception):
    """Raised when circular dependencies are detected in task graph."""

    pass


class TaskScheduler:
    """Resolves task dependencies and creates execution order.

    Uses Kahn's algorithm for topological sorting to determine correct task
    execution order while detecting circular dependencies.
    """

    def __init__(self) -> None:
        """Initialize task scheduler."""
        pass

    def build_dependency_graph(self, tasks: List[Task]) -> Dict[str, List[str]]:
        """Build adjacency list representation of task dependencies.

        Args:
            tasks: List of tasks to build graph from

        Returns:
            Dictionary mapping task ID to list of dependency task IDs
        """
        graph: Dict[str, List[str]] = {}

        for task in tasks:
            graph[task.id] = task.dependencies.copy()

        return graph

    def validate_dependencies(
        self, tasks: List[Task]
    ) -> Tuple[bool, Optional[str]]:
        """Validate task dependencies.

        Checks for:
        - Missing task references
        - Circular dependencies

        Args:
            tasks: List of tasks to validate

        Returns:
            Tuple of (is_valid, error_message)
            error_message is None if valid
        """
        # Build task ID set
        task_ids = {task.id for task in tasks}

        # Check for missing dependencies
        for task in tasks:
            for dep_id in task.dependencies:
                if dep_id not in task_ids:
                    return (
                        False,
                        f"Task '{task.id}' depends on '{dep_id}' which was not found",
                    )

        # Check for circular dependencies
        try:
            self.schedule_tasks(tasks)
            return (True, None)
        except CircularDependencyError as e:
            return (False, str(e))

    def schedule_tasks(self, tasks: List[Task]) -> List[Task]:
        """Schedule tasks in dependency order using topological sort.

        Uses Kahn's algorithm to perform topological sorting.

        Args:
            tasks: List of tasks to schedule

        Returns:
            List of tasks in execution order

        Raises:
            CircularDependencyError: If circular dependencies detected
        """
        if not tasks:
            return []

        # Build task lookup
        task_map = {task.id: task for task in tasks}

        # Build dependency graph (task -> dependencies)
        graph = self.build_dependency_graph(tasks)

        # Build reverse graph (task -> dependents) and in-degree map
        reverse_graph: Dict[str, List[str]] = defaultdict(list)
        in_degree: Dict[str, int] = {task.id: 0 for task in tasks}

        for task_id, dependencies in graph.items():
            for dep_id in dependencies:
                reverse_graph[dep_id].append(task_id)
                in_degree[task_id] += 1

        # Kahn's algorithm
        queue: deque[str] = deque()
        result: List[Task] = []

        # Start with tasks that have no dependencies
        for task_id, degree in in_degree.items():
            if degree == 0:
                queue.append(task_id)

        # Process tasks
        while queue:
            # Get task with no remaining dependencies
            task_id = queue.popleft()
            result.append(task_map[task_id])

            # Reduce in-degree for all dependent tasks
            for dependent_id in reverse_graph[task_id]:
                in_degree[dependent_id] -= 1
                if in_degree[dependent_id] == 0:
                    queue.append(dependent_id)

        # Check for circular dependencies
        if len(result) != len(tasks):
            # Find tasks involved in cycle
            remaining = [
                task_id for task_id, degree in in_degree.items() if degree > 0
            ]
            cycle_info = self._find_cycle(graph, remaining)
            raise CircularDependencyError(
                f"Circular dependency detected: {cycle_info}"
            )

        logger.info(f"Scheduled {len(result)} tasks in dependency order")
        return result

    def _find_cycle(
        self, graph: Dict[str, List[str]], candidates: List[str]
    ) -> str:
        """Find and describe a circular dependency cycle.

        Args:
            graph: Dependency graph
            candidates: Task IDs that may be involved in cycle

        Returns:
            String describing the cycle
        """
        # Use DFS to find cycle
        visited: Set[str] = set()
        rec_stack: Set[str] = set()
        path: List[str] = []

        def dfs(task_id: str) -> bool:
            """DFS to detect cycle."""
            visited.add(task_id)
            rec_stack.add(task_id)
            path.append(task_id)

            for dep_id in graph.get(task_id, []):
                if dep_id not in visited:
                    if dfs(dep_id):
                        return True
                elif dep_id in rec_stack:
                    # Found cycle
                    cycle_start = path.index(dep_id)
                    cycle = path[cycle_start:] + [dep_id]
                    return True

            path.pop()
            rec_stack.remove(task_id)
            return False

        # Try to find cycle starting from candidates
        for task_id in candidates:
            if task_id not in visited:
                if dfs(task_id):
                    # Extract cycle from path
                    if len(path) > 1:
                        return " -> ".join(path)

        # Fallback: just list the tasks involved
        return ", ".join(candidates)
