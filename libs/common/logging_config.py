"""Configuración de logging homogénea entre servicios."""
from __future__ import annotations

import logging
import sys


def configure_logging(service_name: str, level: str = "INFO") -> logging.Logger:
    logger = logging.getLogger(service_name)
    if logger.handlers:
        return logger  # ya configurado (evita handlers duplicados en reload)

    handler = logging.StreamHandler(sys.stdout)
    formatter = logging.Formatter(
        fmt=f"%(asctime)s | %(levelname)-8s | {service_name} | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    handler.setFormatter(formatter)
    logger.addHandler(handler)
    logger.setLevel(level.upper())
    logger.propagate = False
    return logger
