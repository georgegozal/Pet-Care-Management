# Odoo with the Python requirements. The code is not in the image: it is mounted.
FROM odoo:18.0 AS odoo
USER root
COPY requirements.txt /tmp/requirements.txt
RUN pip3 install --break-system-packages --no-cache-dir -r /tmp/requirements.txt
USER odoo

# Only for the tests: Odoo skips those in a browser when it cannot find Chrome.
FROM odoo AS test
USER root
RUN curl --fail --silent --show-error --location --output /tmp/chrome.deb \
        https://dl.google.com/linux/direct/google-chrome-stable_current_amd64.deb \
    && apt-get update \
    && apt-get install --yes --no-install-recommends /tmp/chrome.deb python3-websocket \
    && rm -rf /tmp/chrome.deb /var/lib/apt/lists/*
USER odoo

# The last one is what "docker compose up" builds.
FROM odoo
