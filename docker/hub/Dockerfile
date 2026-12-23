# Hub RTC (API FastAPI + tela web), construído a partir da raiz do repositório.
FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml ./
COPY src ./src
# Data do build, mostrada na tela e em /api/saude (muda a cada build com código novo).
RUN date -u +%Y-%m-%dT%H:%M:%SZ > src/hub_rtc/build_em.txt
RUN pip install --no-cache-dir .
RUN useradd --system --no-create-home hub \
    && mkdir /dados && chown hub /dados
VOLUME /dados
# Sem isto, o glibc guarda em cada thread os 16 MB de cada conferência de senha e o container
# morre por falta de memória numa rajada de logins.
ENV MALLOC_MMAP_THRESHOLD_=131072
USER hub
EXPOSE 8000
CMD ["uvicorn", "hub_rtc.composicao:criar_aplicacao", "--factory", "--host", "0.0.0.0", "--port", "8000"]
