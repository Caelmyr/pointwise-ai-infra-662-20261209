FROM python:3.11-slim
WORKDIR /lab
ENV PYTHONDONTWRITEBYTECODE=1
COPY couponfold ./couponfold
COPY tests ./tests
COPY sample_data ./sample_data
ENTRYPOINT ["python","-B","-m","couponfold"]
