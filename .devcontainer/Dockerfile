FROM mcr.microsoft.com/devcontainers/base:ubuntu-24.04

# Native dependencies for PyWebView's GTK/WebKitGTK backend, plus the
# introspection and Cairo headers needed by the Python GTK bindings.
RUN apt-get update \
    && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
        gobject-introspection \
        gir1.2-girepository-3.0 \
        gir1.2-gtk-3.0 \
        gir1.2-webkit2-4.1 \
        libcairo2-dev \
        libgirepository-2.0-dev \
        libgirepository1.0-dev \
        libgtk-3-dev \
        libwebkit2gtk-4.1-dev \
        pkg-config \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/*
