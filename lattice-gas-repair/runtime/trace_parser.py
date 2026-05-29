"""
Lattice event trace parser.
Reads the arrow-separated event log and produces structured event records
for downstream momentum computation.
"""

import os

DATA_FILE = os.path.join(os.path.dirname(__file__), "lattice_events.log")


def parse_trace(filepath=None):
    """Parse the lattice event trace log into structured records.
    
    Returns a list of event dictionaries with keys:
        seq, particle_id, event_type, detail
    """
    if filepath is None:
        filepath = DATA_FILE

    events = []
    with open(filepath, "r") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith(";"):
                continue
            parts = [p.strip() for p in line.split("->")]
            if len(parts) != 4:
                continue
            seq = int(parts[0])
            particle_id = parts[1]
            event_type = parts[2]
            detail = parts[3]
            events.append({
                "seq": seq,
                "particle_id": particle_id,
                "event_type": event_type,
                "detail": detail,
            })
    return events


def extract_particles(events):
    """Extract the sorted list of unique particle IDs from events."""
    particles = set()
    for ev in events:
        particles.add(ev["particle_id"])
    return sorted(particles)


def parse_collision_state(detail_str):
    """Parse the peer_momentum detail string from a COLLIDE event.
    
    Input format: peer_momentum=particle_alpha:8;particle_beta:5;...
    Returns dict mapping particle_id -> momentum value.
    """
    if not detail_str.startswith("peer_momentum="):
        return {}
    payload = detail_str[len("peer_momentum="):]
    result = {}
    for pair in payload.split(";"):
        if ":" in pair:
            pid, val = pair.split(":", 1)
            result[pid] = int(val)
    return result


if __name__ == "__main__":
    events = parse_trace()
    particles = extract_particles(events)
    print(f"Parsed {len(events)} events for {len(particles)} particles")
    for p in particles:
        count = sum(1 for e in events if e["particle_id"] == p)
        print(f"  {p}: {count} events")
