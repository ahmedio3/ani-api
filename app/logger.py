import logging

logger = logging.getLogger("ani-api")
if not logger.handlers:
    logging.basicConfig(level=logging.INFO)
