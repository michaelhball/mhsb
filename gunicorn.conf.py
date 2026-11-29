"""Gunicorn settings for the container. Gunicorn reads this file from its working directory at start."""

import os

# Cloud Run sets PORT and sends traffic to that port on every interface.
bind = f"0.0.0.0:{os.environ.get('PORT', '8080')}"

# One process with eight threads fits the single vCPU that Cloud Run gives each instance.
workers = 1
threads = 8
timeout = 30

# Gunicorn's control socket takes management commands and writes a socket file under the home directory.
# Nothing manages this server through the socket, and the container user has no home directory.
control_socket_disable = True
