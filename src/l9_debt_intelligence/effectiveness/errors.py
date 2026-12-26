class EffectivenessError(RuntimeError):
    """Base effectiveness measurement failure."""


class OutcomeValidationError(EffectivenessError):
    """An outcome event violates the effectiveness contract."""


class OutcomeIdentityCollision(EffectivenessError):
    """A stored outcome already holds other content under the same identity."""


class EffectivenessVerificationError(EffectivenessError):
    """An effectiveness artifact failed integrity verification."""
