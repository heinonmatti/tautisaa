"""The one kind of error a source can cause."""


class SourceError(Exception):
    """A source did not answer, or answered something else than expected.

    The build then keeps that source's last good values.
    """
