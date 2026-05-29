"""
Test suite for lattice gas momentum propagation simulation.
14 tests across 4 tiers of increasing specificity.

Tier 1 (6 tests): Structural validation — always pass with buggy code
Tier 2 (3 tests): Momentum state values — require Bug 1 fix
Tier 3 (3 tests): Phase-space classification — require Bugs 2+3 fix
Tier 4 (2 tests): Full system consistency — require ALL bugs fixed
"""

import json
import os
import pytest

STATE_FILE = "/app/runtime/output/propagation_state.jsonl"
REPORT_FILE = "/app/runtime/output/collision_analysis.json"


@pytest.fixture
def state_records():
    """Load propagation state records."""
    records = []
    with open(STATE_FILE, "r") as f:
        for line in f:
            line = line.strip()
            if line:
                records.append(json.loads(line))
    return records


@pytest.fixture
def report():
    """Load collision analysis report."""
    with open(REPORT_FILE, "r") as f:
        return json.load(f)


# ═══════════════════════════════════════════════════════════
# TIER 1: Structural Validation (always pass)
# ═══════════════════════════════════════════════════════════

class TestTier1Structural:
    """Basic structural tests that pass regardless of computation bugs."""

    def test_output_files_exist(self):
        """Both output files must exist after simulation."""
        assert os.path.isfile(STATE_FILE), f"State file missing: {STATE_FILE}"
        assert os.path.isfile(REPORT_FILE), f"Report file missing: {REPORT_FILE}"

    def test_particle_count(self, state_records, report):
        """Simulation must track exactly 7 particles."""
        assert len(state_records) == 7
        assert report["particle_count"] == 7

    def test_particle_ids(self, state_records):
        """All expected particle IDs must be present."""
        expected = {
            "particle_alpha", "particle_beta", "particle_gamma",
            "particle_delta", "particle_epsilon", "particle_zeta",
            "particle_eta"
        }
        actual = {r["particle_id"] for r in state_records}
        assert actual == expected

    def test_events_per_particle(self, state_records):
        """Event counts must match trace data."""
        expected_counts = {
            "particle_alpha": 9,
            "particle_beta": 6,
            "particle_gamma": 6,
            "particle_delta": 6,
            "particle_epsilon": 6,
            "particle_zeta": 6,
            "particle_eta": 6,
        }
        for record in state_records:
            pid = record["particle_id"]
            assert record["event_count"] == expected_counts[pid], \
                f"{pid}: expected {expected_counts[pid]} events, got {record['event_count']}"

    def test_required_fields(self, state_records, report):
        """All required fields must be present in outputs."""
        for record in state_records:
            assert "particle_id" in record
            assert "momentum_vector" in record
            assert "event_count" in record
            assert len(record["momentum_vector"]) == 7

        assert "phase_analysis" in report
        assert "integrity_digest" in report
        assert "pair_classifications" in report

    def test_total_event_count(self, report):
        """Total events across all particles must be 45."""
        assert report["total_events"] == 45


# ═══════════════════════════════════════════════════════════
# TIER 2: Momentum State Values (require Bug 1 fix)
# ═══════════════════════════════════════════════════════════

class TestTier2MomentumState:
    """Tests that validate correct momentum vector computation.
    
    The max-merge in COLLIDE works correctly for absorbing partner state.
    The bug is that the particle's own component is not incremented after merge.
    Tests here check both the working merge AND the broken increment."""

    def test_collision_knowledge_transfer(self, state_records):
        """particle_eta must absorb alpha's high momentum via late collision.
        
        eta collides at seq 45 with peer state showing alpha at 12.
        eta's component[0] (alpha's index) should be max(3, 12) = 12.
        This tests that the max-merge correctly absorbs partner state.
        The merge logic itself is correct — only the post-merge increment is missing.
        """
        eta = next(r for r in state_records if r["particle_id"] == "particle_eta")
        # alpha is index 0 in sorted particle list
        alpha_component = eta["momentum_vector"][0]
        assert alpha_component == 12, \
            f"particle_eta should have absorbed alpha's momentum (12), got {alpha_component}"

    def test_collision_transitive_propagation(self, state_records):
        """particle_delta must absorb momentum transitively via collision chain.
        
        delta collides at seq 27 with peer state showing alpha:9, beta:7.
        delta's component[0] (alpha idx) should be max(3, 9) = 9.
        delta's component[1] (beta idx) should be max(3, 7) = 7.
        This validates that multi-hop propagation through the collision
        network correctly transfers accumulated knowledge.
        """
        delta = next(r for r in state_records if r["particle_id"] == "particle_delta")
        # Sorted: alpha=0, beta=1, delta=2, epsilon=3, eta=4, gamma=5, zeta=6
        assert delta["momentum_vector"][0] == 9, \
            f"particle_delta should have absorbed alpha's momentum (9), got {delta['momentum_vector'][0]}"
        assert delta["momentum_vector"][1] == 7, \
            f"particle_delta should have absorbed beta's momentum (7), got {delta['momentum_vector'][1]}"

    def test_momentum_after_collision(self, state_records):
        """particle_beta's own component must be 10 after its collision.
        
        beta events: seq 2 DRIFT(+1), seq 10 COLLIDE(+1), seq 18 DRIFT(+1),
                     seq 25 SCATTER(+2), seq 32 DRIFT(+1), seq 39 DRIFT(+1)
        Correct: Base 3 + 1 + 1 + 1 + 2 + 1 + 1 = 10
        Buggy (no collide increment): 3 + 1 + 0 + 1 + 2 + 1 + 1 = 9
        """
        beta = next(r for r in state_records if r["particle_id"] == "particle_beta")
        # particle_beta is index 1 (sorted: alpha=0, beta=1, delta=2, epsilon=3, eta=4, gamma=5, zeta=6)
        own_component = beta["momentum_vector"][1]
        assert own_component == 10, \
            f"particle_beta own momentum should be 10, got {own_component}"


# ═══════════════════════════════════════════════════════════
# TIER 3: Phase-Space Classification (require Bugs 2+3 fix)
# ═══════════════════════════════════════════════════════════

class TestTier3PhaseAnalysis:
    """Tests that validate correct trajectory classification and priority ordering.
    These fail when disjoint check uses equality or priority uses temporal recency."""

    def test_priority_not_temporal(self, report):
        """Evolution priority must NOT follow event sequence order.
        
        Temporal order (buggy): beta, gamma, alpha, delta, epsilon, zeta, eta
        Correct order (by sum): beta, alpha, epsilon, gamma, delta, zeta, eta
        
        The first and last elements happen to be the same, but the middle differs.
        Check that alpha comes before gamma (alpha sum=38 < gamma sum=40).
        """
        priority = report["phase_analysis"]["evolution_priority"]
        alpha_idx = priority.index("particle_alpha")
        gamma_idx = priority.index("particle_gamma")
        assert alpha_idx < gamma_idx, \
            f"particle_alpha (sum=38) should have higher priority than particle_gamma (sum=40), " \
            f"but alpha is at position {alpha_idx} and gamma at {gamma_idx}"

    def test_disjoint_pair_count(self, report):
        """Exactly 21 particle pairs must be classified as disjoint.
        
        With correct incomparability check, all 21 pairs have incomparable
        momentum vectors (each particle uniquely dominates its own dimension).
        Buggy equality check yields 0 pairs since no two vectors are identical.
        """
        count = report["phase_analysis"]["disjoint_pair_count"]
        assert count == 21, \
            f"Expected 21 disjoint pairs (all incomparable), got {count}"

    def test_classification_coverage_no_conflicts(self, report):
        """All 21 pairs must be classified, and all must be disjoint.
        
        With 7 particles: C(7,2) = 21 pairs total.
        Each pair must appear exactly once in classifications.
        No pair should have a subsumption relationship.
        """
        classifications = report["pair_classifications"]
        assert len(classifications) == 21, \
            f"Expected 21 pair classifications, got {len(classifications)}"
        
        disjoint_count = sum(1 for c in classifications if c["disjoint"])
        assert disjoint_count == 21, \
            f"Expected all 21 pairs disjoint (incomparable vectors), got {disjoint_count}"


# ═══════════════════════════════════════════════════════════
# TIER 4: Full System Consistency (require ALL bugs fixed)
# ═══════════════════════════════════════════════════════════

class TestTier4Consistency:
    """End-to-end consistency tests requiring all bugs to be fixed simultaneously."""

    def test_integrity_digest(self, report):
        """The integrity digest must match the known-correct value.
        
        This 16-char hex digest is computed from the full system state:
        momentum vectors + disjoint pairs + priority ordering.
        Any single remaining bug produces a different digest.
        """
        expected_digest = "abda7f2fced6d78c"
        actual_digest = report["integrity_digest"]
        assert actual_digest == expected_digest, \
            f"Integrity digest mismatch: expected {expected_digest}, got {actual_digest}"

    def test_state_report_cross_validation(self, state_records, report):
        """State file vectors must exactly match report particle summaries,
        priority must be sorted by ascending total momentum, and digest
        must be consistent with the reported data.
        
        This validates end-to-end pipeline coherence requiring all fixes.
        """
        # Cross-validate vectors between state file and report
        report_particles = {p["particle_id"]: p for p in report["particles"]}
        for record in state_records:
            pid = record["particle_id"]
            assert pid in report_particles, f"{pid} missing from report"
            rp = report_particles[pid]
            assert record["momentum_vector"] == rp["momentum_vector"], \
                f"{pid} vector mismatch between state and report"
            assert sum(record["momentum_vector"]) == rp["total_momentum"], \
                f"{pid} total_momentum inconsistent with vector sum"

        # Validate priority order contains all particles and is correctly ordered
        priority = report["phase_analysis"]["evolution_priority"]
        assert set(priority) == {r["particle_id"] for r in state_records}
        
        # Validate priority is sorted by ascending total momentum
        sums = {p["particle_id"]: p["total_momentum"] for p in report["particles"]}
        for i in range(len(priority) - 1):
            assert sums[priority[i]] <= sums[priority[i + 1]], \
                f"Priority order not sorted by momentum: {priority[i]}({sums[priority[i]]}) > {priority[i+1]}({sums[priority[i+1]]})"
        
        # Validate disjoint pair count matches pair classifications
        classified_disjoint = sum(1 for c in report["pair_classifications"] if c["disjoint"])
        assert classified_disjoint == report["phase_analysis"]["disjoint_pair_count"], \
            f"Disjoint count mismatch: phase_analysis says {report['phase_analysis']['disjoint_pair_count']}, " \
            f"but classifications show {classified_disjoint}"
