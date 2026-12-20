"""Host-supplied current conditions. Never derive permissions from a model reply."""

from dataclasses import dataclass

from hopbraid.runtime.checkpoints import Pending
from hopbraid.runtime.journal import digest, encode


def operation_key(pending: Pending) -> str:
    """A branch identifies one logical step per operation, including renewed approvals."""
    return digest(
        encode(
            {
                "workspace": pending.workspace,
                "run": pending.run_id,
                "branch": pending.branch,
                "operation": pending.operation,
            }
        )
    )


@dataclass(frozen=True)
class Current:
    snapshot: Pending
    actor: str
    writers: frozenset[str]
    reviewers: frozenset[str]
    available: bool
    preconditions: bool

    def check(self, approved: Pending, reviewer: str, arguments: str) -> str:
        if (
            not self.actor.strip()
            or self.actor not in self.writers
            or reviewer not in self.reviewers
            or self.available is not True
            or self.preconditions is not True
        ):
            return "denied"
        if (
            self.snapshot.request_id != approved.request_id
            or digest(arguments) != approved.arguments_digest
        ):
            return "stale"
        if approved.remaining_calls < 1:
            return "exhausted"
        return "ready"
