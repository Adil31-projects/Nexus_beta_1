"""Central logger factory."""
import logging
def get_logger(name="NEXUS"):
    return logging.getLogger(name)
