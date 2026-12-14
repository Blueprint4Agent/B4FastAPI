class OutboxStorageError(RuntimeError):
    """Storage failure without database or recipient details."""
