# Odoo with the Python requirements. The code is not in the image: it is mounted.
FROM odoo:18.0
USER root
COPY requirements.txt /tmp/requirements.txt
RUN pip3 install --break-system-packages --no-cache-dir -r /tmp/requirements.txt
USER odoo
