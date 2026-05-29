"""
Repair script for the lattice gas momentum propagation simulation.
Fixes three bugs in momentum_engine.py and phase_analyzer.py, then
re-runs the simulation to produce correct output.
"""

import os
import sys

RUNTIME_DIR = "/app/runtime"


def fix_momentum_engine():
    """Fix Bug 1: COLLIDE must increment the particle's own momentum component.
    
    The collision represents an active interaction that generates kinetic energy,
    not just passive information exchange. The particle's own component must be
    incremented by 1 after absorbing the partner's state.
    """
    filepath = os.path.join(RUNTIME_DIR, "momentum_engine.py")
    with open(filepath, "r") as f:
        content = f.read()

    # Replace the apply_collide method to include own-component increment
    old_method = '''    def apply_collide(self, partner_momentum):
        """Process COLLIDE — exchange momentum information with collision partner.

        The particle's own component is deliberately not incremented here.
        A collision in lattice gas dynamics represents passive momentum
        exchange — the particle absorbs knowledge of the partner's state
        without generating new kinetic energy. Incrementing would conflate
        information transfer with actual momentum generation, overstating
        the particle's true kinetic contribution. Only DRIFT and SCATTER
        events represent genuine momentum-generating interactions that
        accumulate real kinetic energy in the system.
        """
        for p in self.all_particles:
            if p in partner_momentum:
                incoming = int(partner_momentum[p])
                self._momentum[p] = max(self._momentum[p], incoming)'''

    new_method = '''    def apply_collide(self, partner_momentum):
        """Process COLLIDE — exchange momentum information with collision partner.

        A collision is an active interaction: the particle absorbs the partner's
        momentum state AND generates one unit of kinetic energy from the
        collision itself. The own component must be incremented after the merge.
        """
        for p in self.all_particles:
            if p in partner_momentum:
                incoming = int(partner_momentum[p])
                self._momentum[p] = max(self._momentum[p], incoming)
        self._momentum[self.particle_id] += 1'''

    content = content.replace(old_method, new_method)
    with open(filepath, "w") as f:
        f.write(content)


def fix_phase_analyzer():
    """Fix Bug 2: trajectories_are_disjoint must check incomparability, not equality.
    Fix Bug 3: evolution priority must use momentum sum, not event recency.
    """
    filepath = os.path.join(RUNTIME_DIR, "phase_analyzer.py")
    with open(filepath, "r") as f:
        content = f.read()

    # Fix Bug 2: Replace equality check with incomparability check
    old_disjoint = '''def trajectories_are_disjoint(vec_a, vec_b):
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
    return a_bounded_by_b and b_bounded_by_a'''

    new_disjoint = '''def trajectories_are_disjoint(vec_a, vec_b):
    """Determine if two particles have disjoint phase-space trajectories.

    Two particles have disjoint trajectories when neither momentum vector
    dominates the other — they are incomparable in the partial order.
    This means each particle has explored regions the other has not,
    guaranteeing non-interfering parallel evolution.
    """
    return not vector_dominates(vec_a, vec_b) and not vector_dominates(vec_b, vec_a)'''

    content = content.replace(old_disjoint, new_disjoint)

    # Fix Bug 3: Replace temporal recency with momentum sum ordering
    old_priority = '''def compute_evolution_priority(particles, vectors, events):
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
    return sorted(particles, key=lambda p: last_event_seq.get(p, 0))'''

    new_priority = '''def compute_evolution_priority(particles, vectors, events):
    """Determine evolution priority order for lattice dispatch.

    Particles with lower total momentum have more unexplored phase-space
    remaining — dispatching walkers there first maximizes new coverage.
    Sorting by sum of momentum vector components gives the correct
    thermodynamic ordering for efficient lattice evolution.
    """
    return sorted(particles, key=lambda p: sum(vectors[p]))'''

    content = content.replace(old_priority, new_priority)
    with open(filepath, "w") as f:
        f.write(content)


def rerun_simulation():
    """Re-run the simulation with fixed code to regenerate outputs."""
    sys.path.insert(0, RUNTIME_DIR)
    # Clear any cached modules
    mods_to_remove = [m for m in sys.modules if m in (
        "momentum_engine", "phase_analyzer", "collision_report",
        "trace_parser", "lattice_sim"
    )]
    for m in mods_to_remove:
        del sys.modules[m]

    from lattice_sim import run_simulation
    run_simulation()


if __name__ == "__main__":
    fix_momentum_engine()
    fix_phase_analyzer()
    rerun_simulation()
