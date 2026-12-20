FROM python:3.12-slim
WORKDIR /app
RUN useradd -m -u 10001 northstar
COPY . /app
USER northstar
EXPOSE 8765
ENV NORTH_STAR_HOST=0.0.0.0
ENV NORTH_STAR_PORT=8765
HEALTHCHECK --interval=30s --timeout=3s CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8765/api/health')"
CMD ["python", "server.py"]
