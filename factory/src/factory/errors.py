"""Finds the error that matters inside the ones Temporal wraps around it."""

from temporalio.client import WorkflowFailureError
from temporalio.exceptions import ActivityError, ChildWorkflowError

WRAPPERS = (WorkflowFailureError, ActivityError, ChildWorkflowError)


def root_cause(error: BaseException) -> BaseException:
    """Return the error that ended the work."""
    while isinstance(error, WRAPPERS) and error.__cause__:
        error = error.__cause__
    return error
