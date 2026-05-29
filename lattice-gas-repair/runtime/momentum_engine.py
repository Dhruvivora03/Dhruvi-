"""
Particle momentum vector engine.
Maintains per-particle momentum vectors tracking the accumulated kinetic
contribution from each particle's perspective across the lattice system.

Each particle starts with BASE_MOMENTUM units in every dimension of the
momentum space (one dimension per particle in the system). Events modify
the particle's own component:
  - DRIFT: +1 to own component (linear momentum gain)
  - SCATTER: +2 to own component (angular redistribution adds energy)
  - COLLIDE: synchronize knowledge with collision partner

The momentum vector represents the particle's view of the global momentum
distribution — higher values indicate greater observed kinetic activity.
"""

BASE_MOMENTUM = 3


class ParticleMomentum:
    """Tracks the momentum vector for a single particle in the lattice."""

    def __init__(self, particle_id, all_particles):
        self.particle_id = particle_id
        self.all_particles = sorted(all_particles)
        self._momentum = {p: BASE_MOMENTUM for p in self.all_particles}

    def apply_drift(self):
        """Apply a DRIFT event — linear translation adds one unit of momentum."""
        self._momentum[self.particle_id] += 1

    def apply_scatter(self):
        """Apply a SCATTER event — angular redistribution adds two units."""
        self._momentum[self.particle_id] += 2

    def apply_collide(self, partner_momentum):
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
                self._momentum[p] = max(self._momentum[p], incoming)

    def get_vector(self):
        """Return the momentum vector as a list ordered by particle ID."""
        return [self._momentum[p] for p in self.all_particles]

    def get_dict(self):
        """Return the momentum state as a dictionary."""
        return dict(self._momentum)
