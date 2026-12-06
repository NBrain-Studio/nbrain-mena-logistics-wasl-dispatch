FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml README.md LICENSE ./
COPY src ./src
RUN pip install --no-cache-dir .
LABEL org.opencontainers.image.source="https://github.com/NBrain-Studio/nbrain-mena-logistics-wasl-dispatch"
LABEL org.opencontainers.image.description="Saudi TGA Wasl cold-chain, UK TfL PHV compliance, WGS84 Vincenty & last-mile COD ledger MCP"
LABEL org.opencontainers.image.licenses="MIT"
LABEL io.modelcontextprotocol.server.name="io.github.NBrain-Studio/nbrain-mena-logistics-wasl-dispatch"
ENTRYPOINT ["nbrain-logistics-wasl-mcp"]
