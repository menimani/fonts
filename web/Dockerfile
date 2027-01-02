# Cuts the fonts into files for websites. Nothing is installed on the host.
FROM python:3.14-slim@sha256:6d1ef73b35eb9aa9e2e268517bc82e2e8ec7a74dbac397b46c70b020331084d0

COPY requirements.txt /tmp/
RUN pip install --no-cache-dir --disable-pip-version-check -r /tmp/requirements.txt

WORKDIR /work
ENTRYPOINT ["python", "-I"]
