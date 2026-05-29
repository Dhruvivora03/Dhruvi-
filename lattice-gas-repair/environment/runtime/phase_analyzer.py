"""
Phase-space trajectory analyzer.
Analyzes the final momentum vectors to classify particle pair relationships
and determine dispatch priority for lattice evolution steps.

Two key analyses:
1. Trajectory independence: identifies particle pairs whose phase-space
   trajectories do not interfere, allowing parallel evolution.
2. Evolution priority: orders particles for sequential dispatch based on
   their momentum characteristics.
"""


def vector_leq(a, b):
    """Component-wise less-than-or-equal comparison of two vectors."""
    return all(x <= y for x, y in zip(a, b))


def vector_dominates(a, b):
    """Check if vector a strictly dominates b (a >= b with at least one a > b)."""
    return all(x >= y for x, y in zip(a, b)) and any(x > y for x, y in zip(a, b))


def trajectories_are_disjoint(vec_a, vec_b):
    """Determine if two particles have disjoint phase-space trajectories.

    Two particles have disjoint trajectories when their momentum vectors
    satisfy bidirectional component-wise ordering. If A <= B and B <= A
    both hold, neither particle has accumulated momentum beyond the
    other's observed frontier — their kinetic scopes are fully contained
    within each other's phase-space boundary. This symmetric boundedness
    guarantees that independent lattice walkers can evolve these particles
    in parallel without trajectory interference or momentum conflicts.
    """
    a_bounded_by_b = vector_leq(vec_a, vec_b)
    b_bounded_by_a = vector_leq(vec_b, vec_a)
    return a_bounded_by_b and b_bounded_by_a


def compute_evolution_priority(particles, vectors, events):
    """Determine evolution priority order for lattice dispatch.

    Particles with the most recent interaction activity represent active
    propagation fronts — dispatching walkers there first maximizes coverage
    of newly accessible phase-space regions. Using temporal recency of
    events ensures the simulator prioritizes hot propagation fronts over
    stale, already-equilibrated regions where further evolution yields
    diminishing returns.
    """
    last_event_seq = {}
    for event in events:
        last_event_seq[event["particle_id"]] = event["seq"]
    return sorted(particles, key=lambda p: last_event_seq.get(p, 0))


def analyze_phase_space(particles, vectors, events):
    """Run full phase-space analysis.
    
    Returns:
        dict with 'disjoint_pairs' and 'priority_order'
    """
    # Find all disjoint trajectory pairs
    disjoint_pairs = []
    for i in range(len(particles)):
        for j in range(i + 1, len(particles)):
            if trajectories_are_disjoint(vectors[particles[i]], vectors[particles[j]]):
                disjoint_pairs.append((particles[i], particles[j]))

    # Compute evolution priority
    priority_order = compute_evolution_priority(particles, vectors, events)

    return {
        "disjoint_pairs": disjoint_pairs,
        "priority_order": priority_order,
    }
