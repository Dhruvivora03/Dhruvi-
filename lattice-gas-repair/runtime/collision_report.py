"""
Collision analysis report writer.
Generates the final collision_analysis.json report from computed
momentum states and phase-space analysis results.
"""

import json
import hashlib
import os

from phase_analyzer import trajectories_are_disjoint, analyze_phase_space


OUTPUT_DIR = os.path.join(os.path.dirname(__file__), "output")


def compute_digest(state_records, analysis):
    """Compute a deterministic 16-char hex digest of the full system state.
    
    Combines momentum vectors and analysis results into a canonical
    string representation, then hashes for integrity verification.
    """
    canonical_parts = []
    
    # Add sorted particle momentum vectors
    for record in sorted(state_records, key=lambda r: r["particle_id"]):
        vec_str = ",".join(str(v) for v in record["momentum_vector"])
        canonical_parts.append(f"{record['particle_id']}:{vec_str}")
    
    # Add disjoint pair classification
    for pair in sorted(analysis["disjoint_pairs"]):
        canonical_parts.append(f"disjoint:{pair[0]}+{pair[1]}")
    
    # Add priority ordering
    canonical_parts.append("priority:" + ",".join(analysis["priority_order"]))
    
    payload = "|".join(canonical_parts)
    return hashlib.sha256(payload.encode()).hexdigest()[:16]


def write_report(state_records, particles, vectors, events):
    """Generate and write the collision analysis report.
    
    The report includes per-particle momentum summaries, phase-space
    trajectory classification, and a system integrity digest.
    """
    analysis = analyze_phase_space(particles, vectors, events)
    
    # Build particle summaries
    particle_summaries = []
    for record in sorted(state_records, key=lambda r: r["particle_id"]):
        pid = record["particle_id"]
        vec = record["momentum_vector"]
        particle_summaries.append({
            "particle_id": pid,
            "momentum_vector": vec,
            "total_momentum": sum(vec),
            "event_count": record["event_count"],
        })
    
    # Build pair classifications using the analyzer's function
    pair_classifications = []
    for i in range(len(particles)):
        for j in range(i + 1, len(particles)):
            pa, pb = particles[i], particles[j]
            is_disjoint = trajectories_are_disjoint(vectors[pa], vectors[pb])
            pair_classifications.append({
                "pair": [pa, pb],
                "disjoint": is_disjoint,
            })
    
    digest = compute_digest(state_records, analysis)
    
    report = {
        "simulation": "lattice_gas_momentum_propagation",
        "particle_count": len(particles),
        "total_events": sum(r["event_count"] for r in state_records),
        "particles": particle_summaries,
        "phase_analysis": {
            "disjoint_pair_count": len(analysis["disjoint_pairs"]),
            "disjoint_pairs": [list(p) for p in analysis["disjoint_pairs"]],
            "evolution_priority": analysis["priority_order"],
        },
        "pair_classifications": pair_classifications,
        "integrity_digest": digest,
    }
    
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    output_path = os.path.join(OUTPUT_DIR, "collision_analysis.json")
    with open(output_path, "w") as f:
        json.dump(report, f, indent=2)
    
    return report
